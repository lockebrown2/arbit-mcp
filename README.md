# Arbit Agent MCP server

[![Arbit Agent MCP connector – tool definition quality and endpoint health on Glama](https://glama.ai/mcp/connectors/com.arbitapi/agent/badges/score.svg)](https://glama.ai/mcp/connectors/com.arbitapi/agent) [![M8ven Score](https://m8ven.ai/badge/mcp/lockebrown2-arbit-mcp-2xuw47?v=ff50bf79c5015afeee80438121b3885f)](https://m8ven.ai/mcp/lockebrown2-arbit-mcp-2xuw47?s=readme)

<img src="https://arbitapi.com/apple-touch-icon.png" width="64" align="right" alt="Arbit">

Give your AI assistant a real browser. Arbit Agent is a hosted browser agent with a 1.9s median step. ChatGPT, Claude, Cursor, VS Code or your own agent sends it a task in plain words. Through the [REST API](https://agent.arbitapi.com/developers) you can also attach up to 5 files (images, documents and more) for the agent to read or upload. Arbit runs the task in a real browser and returns the result as text, JSON or a downloadable file.

Use it for jobs your assistant's own browsing can't do: public sites that block bots, multi-step work behind forms and logins, and results you need as a file.

- **Server URL:** `https://agent.arbitapi.com/mcp` (Streamable HTTP)
- **Sign-in:** OAuth. Approve with your Arbit key, or get **100 free credits** when you connect. Clients without OAuth can send `Authorization: Bearer <your Arbit key>`.
- **Browsers:** Standard (datacenter), or Stealth (residential IPs, CAPTCHA solving) for public sites that block bots. Stealth and CAPTCHA solving are only for public pages.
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
price, stock and delivery date with links. Use the Stealth browser.
```

In our run this took 20 Stealth steps (76 credits). It came back with all three stores: price, stock, delivery date and link. Your assistant then turns the table into a recommendation.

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

The session keeps you logged in, so the follow-up "now last month's" doesn't need a second sign-in.

## Tools

| Tool | What it does |
| --- | --- |
| `run_task` | Runs a task in a browser and returns the task object. Takes `task`, `browser` (`auto`, the default, starts on Standard and goes on in Stealth if a site blocks it; `local` = Standard, `cloud` = Stealth), `max_steps`, `keep_session` (keeps the browser open for follow-ups; otherwise every call starts fresh), `session_id` (continue a kept session), `output_schema`, `recipe_id` and `deterministic_only` (see [Recipes](#recipes)). If the task runs longer than 50 seconds, it returns the task `id` to poll. |
| `get_task` | Returns a task's status and result by `id`, with `execution_mode` and `recipe_id` (read-only). |
| `stop_task` | Stops a queued or running task. |
| `list_tasks` | Lists your recent tasks, newest first, with their ids and status. Filter with `status`, cap with `limit`. Use it to find a task id you lost (read-only). |
| `list_sessions` | Lists your sessions and the `session_id` of each (read-only). |
| `close_session` | Ends a session: its browser closes and its logins and files are deleted. |
| `edit_recipe` | Changes, speeds up or deletes a recipe. Takes `recipe_id`, `action` (`change`, `optimize` or `delete`), `instruction` (for `change`) and `max_steps`. See [Recipes](#recipes). |

## Recipes

A task that completes successfully is saved as a recipe for your key, and the result includes its `recipe_id`. When you send the exact same task again (same text and browser), the recipe replays first; how is decided from what the first run did, with nothing to set. A task that only reads (scraping, data pulls) returns the fresh answer with no model request. A task that clicks replays its clicks, then the agent reads the answer from the page.

- `execution_mode` in the result is `deterministic_replay`, `partial_replay` (the agent took over partway) or `agentic`.
- If a step no longer fits the page, the agent finishes the task and saves its steps as the recipe. The answer says which step broke and why, and `recipe_update` has the details.
- `run_task` with `recipe_id` runs a recipe on purpose. With `deterministic_only: true`, the call is refused when no recipe matches, and after a full replay the agent only writes the answer.
- Without `max_steps`, a task with a recipe gets its replay steps plus the usual 10.
- Resources: `recipes://list` lists your recipes, and `recipes://<recipe_id>` shows each step (typed text is never shown).
- `edit_recipe` with `action: "change"` and an `instruction` has the agent do the task again that way, and its steps become the recipe. `action: "optimize"` has it try other approaches, and the recipe is replaced only if it finds one with fewer steps. Both run a task (nothing replays) and return it like `run_task`; `recipe_update` says what happened. `action: "delete"` removes the recipe.
- Tasks that buy, send, post or sign in never replay. Session follow-ups and tasks with files are not saved. Steps cost the usual credits.

## Pricing

Credits are shared with Arbit Agent, Arbit Chat and the REST API: 1 credit per Standard step, 4 per Stealth step. Failed tasks are free. New users get 100 free credits, no card needed. Paid packs start at $10 for 1,000 credits. See [arbitapi.com/pricing](https://arbitapi.com/pricing/).

## Links

- Website: https://arbitapi.com
- API docs (REST, webhooks, JSON output, sessions): https://agent.arbitapi.com/developers
- Try it in the browser: https://agent.arbitapi.com
- Privacy: https://arbitapi.com/privacy/ · Terms: https://arbitapi.com/terms/

This repository holds the public listing for the hosted server. The server itself is closed source.

## License

The contents of this repository are licensed under the [Apache License 2.0](LICENSE).
