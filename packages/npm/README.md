# arbit-agent

Give a task in plain words, get the answer from a real browser. JavaScript and TypeScript client for the [Arbit Agent API](https://agent.arbitapi.com/developers). No other packages needed.

```bash
npm install arbit-agent
```

```js
import { Arbit } from "arbit-agent";

const arbit = new Arbit(); // reads your key from ARBIT_KEY, or new Arbit({ apiKey: "your key" })
const task = await arbit.run("Top 3 posts on Hacker News");
console.log(task.result);
```

Get a key with 100 free credits at [agent.arbitapi.com](https://agent.arbitapi.com). Keep it on your server, not in a web page: anyone with it can spend its credits.

## Get JSON

```js
const task = await arbit.run("Get the top 3 stories on https://news.ycombinator.com", {
  output_schema: {
    type: "object",
    properties: { stories: { type: "array", items: {
      type: "object", properties: { title: { type: "string" }, points: { type: "integer" } } } } },
  },
});
console.log(task.output.stories, task.credits_used);
```

If the answer could not be made to match, `task.output` is `null` and `task.output_error` says why. `task.success` is whether the agent says it did the task.

## Options

Every field of the [API's request body](https://agent.arbitapi.com/developers) works, spelled as the API spells it:

```js
await arbit.run("...", { browser: "standard", max_steps: 20 });             // 1 credit per step, at most 20 steps
await arbit.run({ recipe_id: "rcp_...", deterministic_only: true });        // replay a saved recipe without AI
```

## Start now, check later

```js
const { id } = await arbit.start("...");
(await arbit.get(id)).status;                 // queued, running, completed, error or stopped
await arbit.wait(id, { timeoutMs: 300_000 }); // throws WaitTimeout after 5 minutes; the task keeps running
await arbit.stop(id);
await arbit.download(id, "prices.csv");       // a file listed in task.outputs, as a Uint8Array
await arbit.credits();                        // credits left
```

Dropped connections are retried safely: a retry gets the task that was already started, so nothing runs or is charged twice.

## Errors

```js
import { ArbitError, OutOfCredits, TaskFailed } from "arbit-agent";

try {
  await arbit.run("...");
} catch (e) {
  if (e instanceof OutOfCredits) console.log("Buy more at", e.buyUrl);
  else if (e instanceof TaskFailed) console.log(e.message, e.task.steps); // the task ended as error or stopped
  else if (e instanceof ArbitError) console.log(e.message, e.status);     // a wrong key, an invalid option, no connection
  else throw e;
}
```

## Webhooks

Pass `webhook_url` and `webhook_secret` to `start`, then check each call with the raw request body:

```js
import { verifyWebhook } from "arbit-agent";

if (!verifyWebhook(rawBody, req.headers["x-arbit-signature"], secret)) {
  // not from Arbit, or older than 5 minutes: reject it
}
```

## What it sends

Your request, your key, a retry key, and the package's name and version (`arbit-agent-js/x.y.z`), which lets Arbit count tasks from this package. Nothing else about you or your computer.

Node 18 or newer, as an ES module (`import`). Apache-2.0.
