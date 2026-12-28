"""The client against a pretend server. Run: python -m unittest discover -s tests"""
import hashlib
import hmac
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import arbit_agent
from arbit_agent import Arbit, ArbitError, OutOfCredits, Task, TaskFailed, WaitTimeout, verify_webhook

SECRET = "s3cret"


class Handler(BaseHTTPRequestHandler):
    def _any(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.server.seen.append((self.command, self.path, dict(self.headers), json.loads(self.rfile.read(n) or b"null")))
        status, body, headers = self.server.replies.pop(0)
        if status is None:  # drop the connection
            self.close_connection = True
            return
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = _any

    def log_message(self, *args):
        pass


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.seen, self.server.replies = [], []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        for name, value in (("POLL_SECONDS", 0.01), ("RETRY_DELAYS", (0.01, 0.01))):
            p = mock.patch.object(arbit_agent, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.arbit = Arbit("akc-test", base_url=f"http://127.0.0.1:{self.server.server_port}/")

    def replies(self, *replies):
        self.server.replies = [(*r, {}) if len(r) == 2 else r for r in replies]

    def test_run_waits_for_the_answer_and_sends_options_as_given(self):
        self.replies((200, {"id": "a1", "status": "queued"}), (200, {"id": "a1", "status": "running"}),
                     (200, {"id": "a1", "status": "completed", "result": "Hi", "credits_used": 2}))
        task = self.arbit.run("Say hi", browser="standard", some_new_field=1)
        self.assertEqual((str(task), task.credits_used, task["id"], task.output), ("Hi", 2, "a1", None))
        method, path, headers, body = self.server.seen[0]
        self.assertEqual((method, path), ("POST", "/run"))
        self.assertEqual(body, {"task": "Say hi", "browser": "standard", "some_new_field": 1})
        self.assertEqual(headers["Authorization"], "Bearer akc-test")
        self.assertEqual(headers["User-Agent"], f"arbit-agent-python/{arbit_agent.__version__}")

    def test_a_recipe_runs_without_a_task(self):
        self.replies((200, {"id": "a1", "status": "queued"}))
        self.arbit.start(recipe_id="rcp_1", deterministic_only=True)
        self.assertEqual(self.server.seen[0][3], {"recipe_id": "rcp_1", "deterministic_only": True})

    def test_a_retried_start_keeps_its_key_so_it_is_one_task(self):
        self.replies((None, None), (503, {"detail": "restarting"}), (200, {"id": "a1", "status": "queued"}))
        self.assertEqual(self.arbit.start("x").id, "a1")
        keys = {h["Idempotency-Key"] for _, _, h, _ in self.server.seen}
        self.assertEqual((len(self.server.seen), len(keys)), (3, 1))
        self.replies((200, {"id": "a2", "status": "queued"}))
        self.arbit.start("x")
        self.assertNotIn(self.server.seen[-1][2]["Idempotency-Key"], keys)

    def test_errors_say_what_is_wrong_and_are_not_retried(self):
        self.replies((402, {"detail": {"code": "out_of_credits", "message": "Out of credits", "buy_url": "https://b"}}))
        with self.assertRaises(OutOfCredits) as e:
            self.arbit.start("x")
        self.assertEqual((str(e.exception), e.exception.buy_url, e.exception.code, e.exception.status),
                         ("Out of credits", "https://b", "out_of_credits", 402))
        self.replies((401, {"detail": "That API key is not valid."}))
        with self.assertRaisesRegex(ArbitError, "not valid"):
            self.arbit.credits()
        self.replies((422, {"detail": [{"loc": ["body", "max_steps"], "msg": "too big"}]}))
        with self.assertRaisesRegex(ArbitError, "max_steps: too big"):
            self.arbit.start("x", max_steps=999)
        self.replies((500, b"<html>"))
        with self.assertRaisesRegex(ArbitError, "answered 500"):
            self.arbit.start("x")
        self.assertEqual(len(self.server.seen), 4)

    def test_gives_up_after_the_retries(self):
        self.replies(*[(503, {"detail": "busy"})] * 3)
        with self.assertRaisesRegex(ArbitError, "busy"):
            self.arbit.get("a1")

    def test_the_key_is_not_sent_on_by_a_redirect(self):
        self.replies((302, b"", {"Location": "/elsewhere"}))
        with self.assertRaises(ArbitError):
            self.arbit.credits()
        self.assertEqual(len(self.server.seen), 1)

    def test_a_task_that_fails_raises_with_the_task(self):
        for status in ("error", "stopped"):
            self.replies((200, {"id": "a1", "status": status, "error": "page changed"}))
            with self.assertRaisesRegex(TaskFailed, "page changed") as e:
                self.arbit.wait("a1")
            self.assertEqual(e.exception.task.status, status)

    def test_wait_can_time_out(self):
        self.replies(*[(200, {"id": "a1", "status": "running"})] * 50)
        with self.assertRaises(WaitTimeout) as e:
            self.arbit.wait("a1", timeout=0.05)
        self.assertEqual(e.exception.task_id, "a1")

    def test_stop_download_and_credits(self):
        self.replies((200, {}), (200, b"\x00\xff"), (200, {"credits": 12.5}))
        self.arbit.stop("a1")
        self.assertEqual(self.arbit.download("a1", "out/my file.csv"), b"\x00\xff")
        self.assertEqual(self.arbit.credits(), 12.5)
        self.assertEqual([s[:2] for s in self.server.seen], [
            ("POST", "/api/tasks/a1/stop"), ("GET", "/api/tasks/a1/files/out/my%20file.csv"), ("GET", "/api/trial")])

    def test_needs_a_key(self):
        with mock.patch.dict("os.environ", {}, clear=True), self.assertRaisesRegex(ArbitError, "ARBIT_KEY"):
            Arbit()

    def test_a_json_answer_prints_as_json(self):
        task = Task(output={"a": 1}, result="text")
        self.assertEqual(json.loads(str(task)), {"a": 1})
        with self.assertRaises(AttributeError):
            task.no_such_field


class WebhookTest(unittest.TestCase):
    def sign(self, body, at=None):
        t = str(int(at or time.time()))
        return f"t={t},v1=" + hmac.new(SECRET.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()

    def test_webhooks(self):
        body = '{"id":"é"}'.encode()
        self.assertTrue(verify_webhook(body, self.sign(body), SECRET))
        self.assertTrue(verify_webhook(body.decode(), self.sign(body), SECRET))
        self.assertFalse(verify_webhook(body + b" ", self.sign(body), SECRET))
        self.assertFalse(verify_webhook(body, self.sign(body), "other"))
        self.assertFalse(verify_webhook(body, self.sign(body, time.time() - 301), SECRET))
        for bad in (None, "", "junk", "t=,v1=", "t=²,v1=a", f"t={int(time.time())},v1=é"):
            self.assertFalse(verify_webhook(body, bad, SECRET))
        with self.assertRaises(ValueError):
            verify_webhook(body, self.sign(body), "")


if __name__ == "__main__":
    unittest.main()
