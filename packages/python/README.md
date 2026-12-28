# arbit-agent

Give a task in plain words, get the answer from a real browser. Python client for the [Arbit Agent API](https://agent.arbitapi.com/developers). No other packages needed.

```bash
pip install arbit-agent
```

```python
from arbit_agent import Arbit

arbit = Arbit()  # reads your key from ARBIT_KEY, or Arbit("your key")
print(arbit.run("Top 3 posts on Hacker News"))
```

Get a key with 100 free credits at [agent.arbitapi.com](https://agent.arbitapi.com). Keep it on your server: anyone with it can spend its credits.

## Get JSON

```python
task = arbit.run(
    "Get the top 3 stories on https://news.ycombinator.com",
    output_schema={
        "type": "object",
        "properties": {"stories": {"type": "array", "items": {
            "type": "object", "properties": {"title": {"type": "string"}, "points": {"type": "integer"}}}}},
    },
)
print(task.output["stories"], task.credits_used)
```

If the answer could not be made to match, `task.output` is `None` and `task.output_error` says why. `task.success` is whether the agent says it did the task.

## Options

Every field of the [API's request body](https://agent.arbitapi.com/developers) works as a keyword, for example:

```python
arbit.run("...", browser="standard", max_steps=20)         # 1 credit per step, at most 20 steps
arbit.run(recipe_id="rcp_...", deterministic_only=True)    # replay a saved recipe without AI
```

## Start now, check later

```python
task = arbit.start("...")
arbit.get(task.id).status             # queued, running, completed, error or stopped
arbit.wait(task.id, timeout=300)      # raises WaitTimeout after 300 seconds; the task keeps running
arbit.stop(task.id)
arbit.download(task.id, "prices.csv") # a file listed in task.outputs, as bytes
arbit.credits()                       # credits left
```

Dropped connections are retried safely: a retry gets the task that was already started, so nothing runs or is charged twice.

## Errors

```python
from arbit_agent import ArbitError, OutOfCredits, TaskFailed

try:
    arbit.run("...")
except OutOfCredits as e:
    print("Buy more at", e.buy_url)
except TaskFailed as e:      # the task ended as error or stopped
    print(e, e.task.steps)
except ArbitError as e:      # anything else: a wrong key, an invalid option, no connection
    print(e, e.status)
```

## Webhooks

Pass `webhook_url` and `webhook_secret` to `start`, then check each call with the raw request body:

```python
from arbit_agent import verify_webhook

if not verify_webhook(raw_body, headers["X-Arbit-Signature"], secret):
    ...  # not from Arbit, or older than 5 minutes: reject it
```

## What it sends

Your request, your key, a retry key, and the package's name and version (`arbit-agent-python/x.y.z`), which lets Arbit count tasks from this package. Nothing else about you or your computer.

Python 3.9 or newer. Apache-2.0.
