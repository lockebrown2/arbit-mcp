"""Arbit Agent: give a task in plain words, get the answer from a real browser.

    from arbit_agent import Arbit
    print(Arbit().run("Top 3 posts on Hacker News"))

The key comes from ARBIT_KEY. API reference: https://agent.arbitapi.com/developers
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.client import HTTPException
from typing import Any

__version__ = "0.6.0"
__all__ = ["Arbit", "Task", "ArbitError", "OutOfCredits", "TaskFailed", "WaitTimeout", "verify_webhook"]

BASE_URL = "https://agent.arbitapi.com"
ENDED = ("completed", "error", "stopped")
RETRY_STATUS = (502, 503, 504)
RETRY_DELAYS = (1, 2, 4, 8)  # seconds; long enough for a server restart
POLL_SECONDS = 2
WEBHOOK_MAX_AGE = 300


class Task(dict):
    """A task as the API returns it. Read fields as task.result or task["result"]; print(task) shows the answer."""

    id: str
    status: str  # queued, running, completed, error or stopped
    result: str | None  # the answer as text
    output: Any  # the answer as JSON, with output_schema
    output_error: str | None  # why output is None
    success: bool | None  # whether the agent says it did the task
    error: str | None
    steps: int | None
    credits_used: float | None
    outputs: list | None  # files the agent made: [{"name", "size"}]
    session_id: str | None
    recipe_id: str | None
    deviation: dict | None

    def __getattr__(self, name: str) -> Any:
        if name in self or name in Task.__annotations__:
            return self.get(name)
        raise AttributeError(name)

    def __str__(self) -> str:
        if self.output is not None:
            return json.dumps(self.output, ensure_ascii=False, indent=2)
        return str(self.result or "")


class ArbitError(Exception):
    """Anything that went wrong. status is the HTTP status (None if the server was not reached)."""

    def __init__(self, message: str, status: int | None = None, code: str | None = None, detail: Any = None):
        super().__init__(message)
        self.status, self.code, self.detail = status, code, detail


class OutOfCredits(ArbitError):
    """The key can't pay for a step. buy_url is where to buy more."""

    @property
    def buy_url(self) -> str:
        return (self.detail.get("buy_url") if isinstance(self.detail, dict) else None) or f"{BASE_URL}/?buy=1"


class TaskFailed(ArbitError):
    """The task ended as error or stopped. task has the details."""

    def __init__(self, task: Task):
        super().__init__(f"Task {task.id} ended as {task.status}: {task.error or task.result or 'no reason given'}")
        self.task = task


class WaitTimeout(ArbitError):
    """The task was still running when timeout passed. It keeps running: wait(task_id) again, or stop(task_id)."""

    def __init__(self, task_id: str, timeout: float):
        super().__init__(f"Task {task_id} is still running after {timeout:g} seconds")
        self.task_id = task_id


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # the key is never sent on to another address
        return None


class Arbit:
    def __init__(self, api_key: str | None = None, *, base_url: str = BASE_URL):
        self._key = (api_key or os.environ.get("ARBIT_KEY") or "").strip()
        if not self._key:
            raise ArbitError(f"No API key. Set ARBIT_KEY or pass api_key. Get a key at {BASE_URL}")
        self._base = base_url.rstrip("/")
        self._opener = urllib.request.build_opener(_NoRedirect)

    def run(self, task: str | None = None, *, timeout: float | None = None, **options: Any) -> Task:
        """Run a task and wait for it. Raises TaskFailed if it ends as error or stopped.

        options are the API's own fields (browser, max_steps, output_schema, recipe_id, ...), sent as given.
        """
        return self.wait(self.start(task, **options).id, timeout=timeout)

    def start(self, task: str | None = None, *, idempotency_key: str | None = None, **options: Any) -> Task:
        """Start a task and return at once. Pass its id to wait, get or stop."""
        if options.get("stream"):
            raise ArbitError("stream is not supported by this package: use wait, or POST /run directly")
        body = {k: v for k, v in {"task": task, **options}.items() if v is not None}
        # The same key on every retry: the server returns the task it already started instead of a second one.
        headers = {"Idempotency-Key": idempotency_key or str(uuid.uuid4())}
        return Task(self._json("POST", "/run", body, headers))

    def get(self, task_id: str) -> Task:
        """The task as it is now."""
        return Task(self._json("GET", f"/status/{_q(task_id)}"))

    def wait(self, task_id: str, *, timeout: float | None = None) -> Task:
        """Wait for a task to end. timeout is in seconds; by default it waits as long as the task runs."""
        end = None if timeout is None else time.monotonic() + timeout
        while True:
            task = self.get(task_id)
            if task.status == "completed":
                return task
            if task.status in ENDED:
                raise TaskFailed(task)
            if end is not None and time.monotonic() >= end:
                raise WaitTimeout(task_id, timeout)
            time.sleep(POLL_SECONDS if end is None else max(0, min(POLL_SECONDS, end - time.monotonic())))

    def stop(self, task_id: str) -> None:
        """Stop a queued or running task. You pay only for the steps it took."""
        self._request("POST", f"/api/tasks/{_q(task_id)}/stop")

    def download(self, task_id: str, name: str) -> bytes:
        """A file the agent made, by its name in task.outputs."""
        return self._request("GET", f"/api/tasks/{_q(task_id)}/files/{_q(name, '/')}")

    def credits(self) -> float:
        """Credits left on this key."""
        return self._json("GET", "/api/trial")["credits"]

    def _json(self, method: str, path: str, body: Any = None, headers: dict | None = None) -> Any:
        raw = self._request(method, path, body, headers)
        try:
            return json.loads(raw)
        except ValueError:
            raise ArbitError("The server's answer was not JSON") from None

    def _request(self, method: str, path: str, body: Any = None, headers: dict | None = None) -> bytes:
        req = urllib.request.Request(
            self._base + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json",
                     "User-Agent": f"arbit-agent-python/{__version__}", **(headers or {})})
        for delay in (*RETRY_DELAYS, None):
            try:
                with self._opener.open(req, timeout=60) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                with e:
                    error = _error(e.code, e.read())
                if e.code not in RETRY_STATUS:
                    raise error from None
            except Exception as e:  # refused, dropped or timed out
                reason = getattr(e, "reason", e)
                if isinstance(reason, ssl.SSLCertVerificationError):
                    raise ArbitError(f"Could not verify the server's certificate: {reason}. With Python from "
                                     "python.org on a Mac, run its 'Install Certificates.command' once.") from e
                if not isinstance(e, (OSError, HTTPException)):
                    raise
                error = ArbitError(f"Could not reach {self._base}: {reason}")
            if delay is None:
                raise error
            time.sleep(delay)
        raise AssertionError("unreachable")


def _q(value: str, safe: str = "") -> str:
    return urllib.parse.quote(str(value), safe=safe)


def _error(status: int, raw: bytes) -> ArbitError:
    try:
        detail = json.loads(raw)["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    code = None
    message = f"The server answered {status}"
    if isinstance(detail, str):
        message = detail
    elif isinstance(detail, dict):
        code, message = detail.get("code"), detail.get("message") or message
    elif isinstance(detail, list):  # an invalid field: [{"loc": ["body", "max_steps"], "msg": "..."}]
        message = "; ".join(f"{'.'.join(map(str, d.get('loc', [])[1:]))}: {d.get('msg')}" for d in detail)
    kind = OutOfCredits if status == 402 else ArbitError
    return kind(message, status, code, detail)


def verify_webhook(body: bytes | str, signature: str | None, secret: str) -> bool:
    """Whether a webhook came from Arbit in the last 5 minutes.

    body is the raw request body, before any JSON parsing. signature is the X-Arbit-Signature header.
    """
    if not secret:
        raise ValueError("secret is empty")
    parts = dict(p.strip().split("=", 1) for p in (signature or "").split(",") if "=" in p)
    t, given = parts.get("t", ""), parts.get("v1", "")
    if not (t.isascii() and t.isdigit()) or abs(time.time() - int(t)) >= WEBHOOK_MAX_AGE:
        return False
    raw = body.encode() if isinstance(body, str) else body
    want = hmac.new(secret.encode(), t.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want.encode(), given.encode())
