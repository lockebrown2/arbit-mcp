// Arbit Agent: give a task in plain words, get the answer from a real browser.
//
//   import { Arbit } from "arbit-agent";
//   console.log((await new Arbit().run("Top 3 posts on Hacker News")).result);
//
// The key comes from ARBIT_KEY. API reference: https://agent.arbitapi.com/developers
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";

export const VERSION = "0.6.0";
const BASE_URL = "https://agent.arbitapi.com";
const RETRY_STATUS = [502, 503, 504];
const RETRY_DELAYS = [1000, 2000, 4000, 8000]; // long enough for a server restart
const POLL_MS = 2000;
const REQUEST_MS = 120_000;
const WEBHOOK_MAX_AGE = 300; // seconds
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/** Anything that went wrong. status is the HTTP status (undefined if the server was not reached). */
export class ArbitError extends Error {
  constructor(message, { status, code, detail, cause } = {}) {
    super(message, cause === undefined ? undefined : { cause });
    this.name = new.target.name;
    Object.assign(this, { status, code, detail });
  }
}

/** The key can't pay for a step. buyUrl is where to buy more. */
export class OutOfCredits extends ArbitError {
  get buyUrl() { return this.detail?.buy_url || `${BASE_URL}/?buy=1`; }
}

/** The task ended as error or stopped. task has the details. */
export class TaskFailed extends ArbitError {
  constructor(task) {
    super(`Task ${task.id} ended as ${task.status}: ${task.error || task.result || "no reason given"}`);
    this.task = task;
  }
}

/** The task was still running when timeoutMs passed. It keeps running: wait(taskId) again, or stop(taskId). */
export class WaitTimeout extends ArbitError {
  constructor(taskId, timeoutMs) {
    super(`Task ${taskId} is still running after ${timeoutMs / 1000} seconds`);
    this.taskId = taskId;
  }
}

/** A task as the API returns it. String(task) is the answer. */
export class Task {
  constructor(data) { Object.assign(this, data); }
  toString() { return this.output != null ? JSON.stringify(this.output, null, 2) : String(this.result ?? ""); }
}

export class Arbit {
  #key;
  #base;

  constructor({ apiKey = process.env.ARBIT_KEY, baseUrl = BASE_URL } = {}) {
    this.#key = (apiKey || "").trim();
    if (!this.#key) throw new ArbitError(`No API key. Set ARBIT_KEY or pass apiKey. Get a key at ${BASE_URL}`);
    this.#base = baseUrl.replace(/\/+$/, "");
  }

  /** Run a task and wait for it. Throws TaskFailed if it ends as error or stopped. */
  async run(task, options = {}) {
    if (task && typeof task === "object") [task, options] = [undefined, task];
    const { timeoutMs, ...rest } = options;
    return this.wait((await this.start(task, rest)).id, { timeoutMs });
  }

  /** Start a task and return at once. Pass its id to wait, get or stop. */
  async start(task, options = {}) {
    if (task && typeof task === "object") [task, options] = [undefined, task];
    const { idempotencyKey, ...rest } = options;
    if (rest.stream) throw new ArbitError("stream is not supported by this package: use wait, or POST /run directly");
    // The same key on every retry: the server returns the task it already started instead of a second one.
    return new Task(await this.#json("POST", "/run", { task: task ?? undefined, ...rest },
      { "Idempotency-Key": idempotencyKey || randomUUID() }));
  }

  /** The task as it is now. */
  async get(taskId) {
    return new Task(await this.#json("GET", `/status/${encodeURIComponent(taskId)}`));
  }

  /** Wait for a task to end; by default as long as it runs. */
  async wait(taskId, { timeoutMs } = {}) {
    const end = timeoutMs == null ? Infinity : performance.now() + timeoutMs;
    for (;;) {
      const task = await this.get(taskId);
      if (task.status === "completed") return task;
      if (task.status === "error" || task.status === "stopped") throw new TaskFailed(task);
      const left = end - performance.now();
      if (left <= 0) throw new WaitTimeout(taskId, timeoutMs);
      await sleep(Math.min(POLL_MS, left));
    }
  }

  /** Stop a queued or running task. You pay only for the steps it took. */
  async stop(taskId) {
    await this.#request("POST", `/api/tasks/${encodeURIComponent(taskId)}/stop`);
  }

  /** A file the agent made, by its name in task.outputs. */
  async download(taskId, name) {
    const path = String(name).split("/").map(encodeURIComponent).join("/");
    return this.#request("GET", `/api/tasks/${encodeURIComponent(taskId)}/files/${path}`);
  }

  /** Credits left on this key. */
  async credits() {
    return (await this.#json("GET", "/api/trial")).credits;
  }

  async #json(...args) {
    const raw = await this.#request(...args);
    try {
      return JSON.parse(new TextDecoder().decode(raw));
    } catch {
      throw new ArbitError("The server's answer was not JSON");
    }
  }

  async #request(method, path, body, headers = {}) {
    const init = {
      method,
      redirect: "error", // the key is never sent on to another address
      body: body === undefined ? undefined : JSON.stringify(body),
      headers: {
        Authorization: `Bearer ${this.#key}`,
        "Content-Type": "application/json",
        "User-Agent": `arbit-agent-js/${VERSION}`,
        ...headers,
      },
    };
    for (let i = 0; ; i++) {
      let error;
      try {
        const r = await fetch(this.#base + path, { ...init, signal: AbortSignal.timeout(REQUEST_MS) });
        const raw = new Uint8Array(await r.arrayBuffer());
        if (r.ok) return raw;
        error = toError(r.status, raw);
      } catch (e) { // refused, dropped or timed out
        error = new ArbitError(`Could not reach ${this.#base}: ${e.cause?.message || e.message}`, { cause: e });
      }
      if ((error.status && !RETRY_STATUS.includes(error.status)) || i >= RETRY_DELAYS.length) throw error;
      await sleep(RETRY_DELAYS[i]);
    }
  }
}

function toError(status, raw) {
  let detail;
  try { detail = JSON.parse(new TextDecoder().decode(raw)).detail; } catch { /* not JSON */ }
  let message = `The server answered ${status}`;
  if (typeof detail === "string") message = detail;
  else if (Array.isArray(detail)) // an invalid field: [{ loc: ["body", "max_steps"], msg: "..." }]
    message = detail.map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
  else if (detail?.message) message = detail.message;
  return new (status === 402 ? OutOfCredits : ArbitError)(message, { status, code: detail?.code, detail });
}

/**
 * Whether a webhook came from Arbit in the last 5 minutes.
 * body is the raw request body, before any JSON parsing. signature is the X-Arbit-Signature header.
 */
export function verifyWebhook(body, signature, secret) {
  if (!secret) throw new TypeError("secret is empty");
  if (typeof body !== "string" && !(body instanceof Uint8Array))
    throw new TypeError("body must be the raw request body (a string, Buffer or Uint8Array), not parsed JSON");
  const parts = Object.fromEntries(String(signature ?? "").split(",").map((p) => {
    const i = p.indexOf("=");
    return [p.slice(0, i).trim(), p.slice(i + 1).trim()];
  }));
  const { t = "", v1 = "" } = parts;
  if (!/^\d+$/.test(t) || Math.abs(Date.now() / 1000 - Number(t)) >= WEBHOOK_MAX_AGE) return false;
  const want = Buffer.from(createHmac("sha256", secret).update(`${t}.`).update(body).digest("hex"));
  const given = Buffer.from(v1);
  return given.length === want.length && timingSafeEqual(given, want);
}
