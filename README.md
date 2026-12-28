# Arbit Agent MCP server

[![Arbit Agent MCP connector – tool definition quality and endpoint health on Glama](https://glama.ai/mcp/connectors/com.arbitapi/agent/badges/score.svg)](https://glama.ai/mcp/connectors/com.arbitapi/agent) [![M8ven Score](https://m8ven.ai/badge/mcp/lockebrown2-arbit-mcp-2xuw47?v=ff50bf79c5015afeee80438121b3885f)](https://m8ven.ai/mcp/lockebrown2-arbit-mcp-2xuw47?s=readme)

<img src="https://arbitapi.com/apple-touch-icon.png" width="64" align="right" alt="Arbit">

Give your AI assistant a real browser. Arbit Agent is a hosted browser agent with a 1.9s median step. ChatGPT, Claude, Cursor, VS Code or your own agent sends it a task in plain words. Through the [REST API](https://agent.arbitapi.com/developers) you can also attach up to 5 files (images, documents and more) for the agent to read or upload. Arbit runs the task in a real browser and returns the result as text, JSON or a downloadable file.

Use it for jobs your assistant's own browsing can't do: public sites that block bots, multi-step work behind forms and logins, and results you need as a file.

- **Server URL:** `https://agent.arbitapi.com/mcp` (Streamable HTTP)
- **Sign-in:** OAuth. Approve with your Arbit key, or get **100 free credits** when you connect. Clients without OAuth can send `Authorization: Bearer <your Arbit key>`.
- **Browser modes:** `auto` (default) starts in `standard` and switches to `stealth` only if a site shows a bot wall or CAPTCHA. `standard` is a datacenter IP at 1 credit per step. `stealth` adds residential IPs and CAPTCHA solving from step 1 at 4 credits per step, for public pages only. Both run on Arbit's servers, not on your computer. In the REST API the same modes are called `local` and `cloud`; there, `local` means Standard on our servers, not your own machine.
- **Registry:** listed on the Official MCP Registry as `com.arbitapi/agent`

# Read more detailed documentation on our developer page at [ArbitAPI.com](https://agent.arbitapi.com/developers)

## Connect

| App | How |
| --- | --- |
| ChatGPT | Open chatgpt.com/plugins, choose **Add custom MCP server**, paste the server URL, choose OAuth, then sign in. |
| Claude | Go to **Settings**, then **Connectors**, then **Add custom connector**. Paste the server URL and sign in. |
| Cursor | Use the **Add to Cursor** button on [the API docs](https://agent.arbitapi.com/developers#mcp), or add the JSON below to `~/.cursor/mcp.json`. |
| VS Code | Use the **Add to VS Code** button on [the API docs](https://agent.arbitapi.com/developers#mcp). |
| Claude Code | `claude mcp add --transport http arbit https://agent.arbitapi.com/mcp`, then run `/mcp` to sign in. |

```json
{
  "mcpServers": {
    "arbit": { "url": "https://agent.arbitapi.com/mcp" }
  }
}
```

## Examples

### Price and stock check on public sites that block bots

```
@Arbit check Amazon, Best Buy and Walmart for the Sony WH-1000XM6. Give me a table of
price, stock and delivery date with links.
```

With the default `auto` mode, the agent starts in `standard` and moves to `stealth` only on a store that blocks it; `browser_escalated` in the result says whether it did. In our run with `stealth` from the start this took 20 steps (76 credits). It came back with all three stores: price, stock, delivery date and link. Your assistant then turns the table into a recommendation.

### Forms and sign-ups

```
@Arbit sign me up for the waitlist on these 5 sites with a new email address.
```

The agent creates an email address on your behalf, fills each form and confirms the email.

### Research to a file

```
@Arbit pull the pricing tiers of these 8 competitors into a spreadsheet.
```

Your assistant plans the work, Arbit visits each site, and you download the file.

### Ongoing work in one session

```
@Arbit log into my supplier portal and download this month's invoices.
```

Your assistant calls `run_task` with `keep_session: true` and a `session_name` such as "Supplier portal". The result has a `session_id`, `browser_live`, `live_expires_at` and `live_url`.

- **Live browser, 60 seconds:** the browser (open tabs, cookies, logins) stays warm for 60 seconds after each task. A follow-up such as "now last month's" sent with the `session_id` in that window is still logged in.
- **After 60 seconds idle:** the live browser closes. A follow-up with the same `session_id` starts in a fresh, blank browser that still has the session's conversation context, screenshots and files.
- **How long a session is kept:** 24 hours after its last task, or 30 days on a Commercial plan. `close_session` is optional; it ends one early.
- **Watch or take control:** `live_url` is https://agent.arbitapi.com. Logged in there with the same API key, you see all your sessions and tasks, watch the browser live, and can take control while a task runs, for example to sign in or enter a 2FA code.

## Tools

| Tool | What it does |
| --- | --- |
| `run_task` | Runs a new browser task (agentic execution) or replays a saved recipe as it is (`deterministic_replay`, with `recipe_id` or automatically for a task completed before). To modify, re-record, optimize or delete a recipe, use `edit_recipe` instead. Takes `task`, `browser` (`auto` default, `standard`, `stealth`), `max_steps` (caps total browser steps and so the credits: `standard` 1 per step, `stealth` 4, `auto` 1 until a bot wall or CAPTCHA makes it switch, then 4), `keep_session`, `session_name`, `session_id`, `output_schema`, `recipe_id`, `deterministic_only` and `wait_seconds`. Returns `status`, `result`, `output`, `credits_used`, `browser`, `browser_escalated`, `execution_mode`, `recipe_id`, `session_id`, `session_name`, `browser_live`, `live_expires_at` and `live_url`. If the task runs longer than `wait_seconds` (50 by default), it returns the task `id` to poll with `get_task`. |
| `get_task` | Returns a task's status and result by `id`, with the same fields as `run_task` (read-only). |
| `stop_task` | Stops a queued or running task. Steps already taken are charged. |
| `list_tasks` | Lists your recent tasks, newest first, with their ids and status. Filter with `status`, cap with `limit`. Use it to find a task id you lost (read-only). |
| `list_sessions` | Lists your sessions with `id`, `session_name`, `open`, `busy`, `browser`, `browser_live`, `live_expires_at`, `live_url` and `expires_at` (read-only). |
| `close_session` | Optional: ends a session before it expires. Its live browser closes at once, and its logins, conversation context, screenshots and files are deleted. Finished task results stay readable with `get_task`. |
| `edit_recipe` | Modifies, optimizes or deletes a saved recipe (see `recipes://list` and `recipes://{recipe_id}`). To run a recipe as it is, use `run_task` with `recipe_id`. Takes `recipe_id`, `action` (`change`, `optimize`, `delete` or `update`), `instruction` (for `change`), `name`, `saved_by_user` and `deterministic_only` (for `update`, free), `max_steps` and `wait_seconds`. `change` and `optimize` are live agentic runs capped by `max_steps` that return a task id to poll with `get_task`. `change` is billed per step at the recipe's mode, with no base fee. `optimize` is billed the same per-step rate only when it finds a faster recipe, and costs 0 credits when it fails or finds no improvement. `delete` removes the recipe immediately. |

### Resources

| URI | What it returns |
| --- | --- |
| `recipes://list` | Your saved recipes: `id`, `task`, `browser`, `step_count` and `uri` of each. |
| `recipes://{recipe_id}` | One recipe: `id`, `task`, `browser`, `step_count`, `replay_credits`, ordered `steps` (typed text is never shown), `created_at` and `last_used`. `replay_credits` is what one completed replay costs: 1 base credit + 1 step per 4 replayed actions (`ceil(actions / 4)`), +1 step when AI checks or writes the answer, at the mode's credits per step. |
| `sessions://{session_id}` | One session: `id`, `session_name`, `open`, `busy`, `browser`, `browser_live`, `live_expires_at`, `live_url` and `expires_at`. |

## Recipes

A task that completes successfully is saved as a recipe for your key, and the result includes its `recipe_id`. When you send the exact same task again (same text and browser), the recipe replays first; how is decided from what the first run did, with nothing to set. A task that only reads (scraping, data pulls) returns the fresh answer with no model request. A task that clicks replays its clicks, then the agent reads the answer from the page.

- `execution_mode` in the result is `deterministic_replay`, `partial_replay` (the agent took over partway) or `agentic`.
- If a step no longer fits the page, the agent finishes the task and saves its steps as the recipe. The answer says which step broke and why, and `recipe_update` has the details.
- `run_task` with `recipe_id` runs a recipe on purpose. `deterministic_only` says how much AI may do; left out, the recipe's own setting applies:
  - `true`: no AI. The steps and code of a recipe you saved (`saved_by_user`) give the answer. If a step no longer fits the page or a check rejects the answer, the run ends as `stopped`, with the reason, and the steps that ran are charged. It is refused, at no cost, when no recipe matches, the recipe is not saved, or AI has to read its answer.
  - `"hybrid"`: needs a recipe. AI checks the answer every time but never rewrites it. If a step breaks or the answer looks wrong, the agent reads the live page and finishes the task.
  - `false`: the recipe replays and the agent helps when needed.
- `deviation` is in the result when a recipe did not go as expected: what happened, at which step, how it ended and a `message` for the user.
- Without `max_steps`, a task with a recipe gets its replay steps plus the usual 10.
- Resources: `recipes://list` lists your recipes, and `recipes://{recipe_id}` shows each step (typed text is never shown).
- `edit_recipe` with `action: "change"` and an `instruction` has the agent do the task again that way, and its steps become the recipe. `action: "optimize"` first trims the recipe for free, then has the agent look for a shorter way; the recipe is replaced only if it finds one with fewer actions. Optimize costs 1 credit per step (4 in stealth) only when it finds a faster recipe, and 0 credits if it fails or finds no improvement. Both run a live agentic task (nothing replays) and return it like `run_task`; `recipe_update` says what happened. `action: "delete"` removes the recipe.
- A completed replay (`deterministic_replay` or `partial_replay`) costs 1 base credit + 1 step per 4 replayed actions (`ceil(actions / 4)`), + the steps AI takes when it reads the page, checks, writes or finishes the answer. Steps are 1 credit in `standard` and 4 in `stealth`. In `standard`, a 4-action replay costs 2 credits and an 8-action replay costs 3. A failed or stopped replay has no base fee.
- Tasks that buy, send, post or sign in never replay. Session follow-ups and tasks with files are not saved.

## Pricing

Credits are shared with Arbit Agent, Arbit Chat and the REST API: 1 credit per `standard` step, 4 per `stealth` step; `auto` pays 1 per step until it switches to `stealth`. Agentic tasks have no base fee, and tasks that fail on our side are free. Recipe replays cost 1 base credit per completed run + 1 step per 4 replayed actions (+ the steps AI takes when it reads the page, checks or writes the answer). `edit_recipe` with `optimize` costs per-step credits only when it finds a faster recipe. New users get 100 free credits, no card needed. Paid packs start at $10 for 1,000 credits. See [arbitapi.com/pricing](https://arbitapi.com/pricing/).

## Links

- Website: https://arbitapi.com
- API docs (REST, webhooks, JSON output, sessions): https://agent.arbitapi.com/developers
- Try it in the browser: https://agent.arbitapi.com
- A2A Agent Card: https://agent.arbitapi.com/.well-known/agent-card.json
- Privacy: https://arbitapi.com/privacy/ · Terms: https://arbitapi.com/terms/

This repository holds the public listing for the hosted server. The server itself is closed source.

## License

The contents of this repository are licensed under the [Apache License 2.0](LICENSE).
