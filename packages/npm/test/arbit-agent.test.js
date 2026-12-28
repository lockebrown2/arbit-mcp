// The client against a pretend server. Run: npm test
import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { createServer } from "node:http";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Arbit, ArbitError, OutOfCredits, Task, TaskFailed, VERSION, WaitTimeout, verifyWebhook } from "../index.js";

async function setup(t, ...replies) {
  const seen = [];
  const server = createServer(async (req, res) => {
    let raw = "";
    for await (const chunk of req) raw += chunk;
    seen.push({ method: req.method, path: req.url, headers: req.headers, body: raw ? JSON.parse(raw) : null });
    const [status, body, headers = {}] = replies.length > 1 ? replies.shift() : replies[0];
    if (status === null) return req.socket.destroy();
    res.writeHead(status, headers).end(Buffer.isBuffer(body) ? body : JSON.stringify(body));
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  t.after(() => { server.closeAllConnections?.(); server.close(); });
  return { seen, arbit: new Arbit({ apiKey: "akc-test", baseUrl: `http://127.0.0.1:${server.address().port}/` }) };
}

test("run waits for the answer and sends options as given", async (t) => {
  const { seen, arbit } = await setup(t, [200, { id: "a1", status: "queued" }], [200, { id: "a1", status: "running" }],
    [200, { id: "a1", status: "completed", result: "Hi", credits_used: 2 }]);
  const task = await arbit.run("Say hi", { browser: "standard", some_new_field: 1, timeoutMs: 60000 });
  assert.equal(`${task}`, "Hi");
  assert.equal(task.credits_used, 2);
  assert.equal(`${seen[0].method} ${seen[0].path}`, "POST /run");
  assert.deepEqual(seen[0].body, { task: "Say hi", browser: "standard", some_new_field: 1 });
  assert.equal(seen[0].headers.authorization, "Bearer akc-test");
  assert.equal(seen[0].headers["user-agent"], `arbit-agent-js/${VERSION}`);
});

test("a recipe runs without a task", async (t) => {
  const { seen, arbit } = await setup(t, [200, { id: "a1", status: "queued" }]);
  await arbit.start({ recipe_id: "rcp_1", deterministic_only: true });
  assert.deepEqual(seen[0].body, { recipe_id: "rcp_1", deterministic_only: true });
});

test("a retried start keeps its key, so it is one task", async (t) => {
  const { seen, arbit } = await setup(t, [null], [503, { detail: "restarting" }], [200, { id: "a1", status: "queued" }]);
  assert.equal((await arbit.start("x")).id, "a1");
  const keys = new Set(seen.map((s) => s.headers["idempotency-key"]));
  assert.deepEqual([seen.length, keys.size], [3, 1]);
  await arbit.start("x");
  assert.ok(!keys.has(seen.at(-1).headers["idempotency-key"]));
});

test("errors say what is wrong and are not retried", async (t) => {
  const { seen, arbit } = await setup(t,
    [402, { detail: { code: "out_of_credits", message: "Out of credits", buy_url: "https://b" } }],
    [401, { detail: "That API key is not valid." }],
    [422, { detail: [{ loc: ["body", "max_steps"], msg: "too big" }] }], [500, Buffer.from("<html>")]);
  await assert.rejects(arbit.start("x"), (e) => e instanceof OutOfCredits && e.buyUrl === "https://b" &&
    e.message === "Out of credits" && e.status === 402 && e.code === "out_of_credits" && e.name === "OutOfCredits");
  await assert.rejects(arbit.credits(), /not valid/);
  await assert.rejects(arbit.start("x", { max_steps: 999 }), /max_steps: too big/);
  await assert.rejects(arbit.start("x"), /answered 500/);
  assert.equal(seen.length, 4);
});

test("a task that fails throws with the task", async (t) => {
  const { arbit } = await setup(t, [200, { id: "a1", status: "error", error: "page changed" }],
    [200, { id: "a1", status: "stopped", error: "page changed" }]);
  for (const status of ["error", "stopped"])
    await assert.rejects(arbit.wait("a1"), (e) => e instanceof TaskFailed && e.task.status === status && /page changed/.test(e.message));
});

test("wait can time out", async (t) => {
  const { arbit } = await setup(t, [200, { id: "a1", status: "running" }]);
  await assert.rejects(arbit.wait("a1", { timeoutMs: 50 }), (e) => e instanceof WaitTimeout && e.taskId === "a1");
});

test("stop, download and credits", async (t) => {
  const { seen, arbit } = await setup(t, [200, {}], [200, Buffer.from([0, 255])], [200, { credits: 12.5 }]);
  await arbit.stop("a1");
  assert.deepEqual([...await arbit.download("a1", "out/my file.csv")], [0, 255]);
  assert.equal(await arbit.credits(), 12.5);
  assert.deepEqual(seen.map((s) => `${s.method} ${s.path}`),
    ["POST /api/tasks/a1/stop", "GET /api/tasks/a1/files/out/my%20file.csv", "GET /api/trial"]);
});

test("needs a key", () => assert.throws(() => new Arbit({ apiKey: "" }), ArbitError));

test("a JSON answer prints as JSON", () => assert.deepEqual(JSON.parse(`${new Task({ output: { a: 1 } })}`), { a: 1 }));

test("webhooks", () => {
  const secret = "s3cret", body = '{"id":"é"}', now = Math.floor(Date.now() / 1000);
  const sign = (at = now) => `t=${at},v1=${createHmac("sha256", secret).update(`${at}.${body}`).digest("hex")}`;
  assert.ok(verifyWebhook(body, sign(), secret));
  assert.ok(verifyWebhook(Buffer.from(body), sign(), secret));
  assert.ok(!verifyWebhook(body + " ", sign(), secret));
  assert.ok(!verifyWebhook(body, sign(), "other"));
  assert.ok(!verifyWebhook(body, sign(now - 301), secret));
  for (const bad of [undefined, null, "", "junk", "t=,v1=", `t=${now},v1=é`]) assert.ok(!verifyWebhook(body, bad, secret));
  assert.throws(() => verifyWebhook(body, sign(), ""), TypeError);
  assert.throws(() => verifyWebhook({ id: 1 }, sign(), secret), TypeError);
});

test("the version matches package.json", () =>
  assert.equal(VERSION, JSON.parse(readFileSync(new URL("../package.json", import.meta.url))).version));
