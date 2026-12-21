# Dolibarr MCP server

Lets an AI assistant (Claude Code, Claude Desktop or another MCP client) look things up and make changes in Dolibarr.
**Every change needs your click** on a Confirm page that opens in your browser. The assistant cannot click it for you.

## You need

- Python 3.11 or newer.
- Dolibarr with the **REST API module** switched on, reachable from this computer.
- Your Dolibarr user in at least one of these groups: `voice-sales`, `voice-warehouse`, `voice-accountant`,
  `voice-admin`, `voice-release-manager`, `voice-auditor` (create the group in Dolibarr if it is not there).
  The group decides which tools are offered; Dolibarr still checks your own permissions on every call.
- Your API key: Dolibarr, your user card, field "API key".

## Install

Unzip, open a terminal in the folder, then:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

(macOS or Linux: `sh install.sh`.) It makes a private Python environment, asks for the Dolibarr address and your key,
checks them, and prints the line that adds the server to your client. In a source checkout run
`python -m app.mcp setup` instead.

## Tools

The changes and look-ups your role allows, plus:

| Tool | What it does |
|---|---|
| `run_plan` | Several steps as one request: you confirm the list once; risky steps ask again |
| `approval_status` | Waits for the click |
| `cancel_pending` | Drops what is waiting |
| `undo_last` | Undoes the last change (also needs your click) |

Twelve notes on how each area of Dolibarr works are offered as MCP resources.

Which steps run on the first click: the reversible ones and the quote, order and invoice-draft steps. Money, stock,
bank, deletes, merges, validating an invoice, and anything with a warning ask again.

## Settings (`mcp.env` in this folder)

| Setting | Meaning |
|---|---|
| `DOLIBARR_BASE_URL` | Address of the Dolibarr API, ending in `/api/index.php` |
| `DOLIBARR_MCP_TOOLSETS` | Offer fewer areas, e.g. `sales_orders,invoices` (empty: all). A wrong name lists the right ones |
| `DOLIBARR_MCP_WAIT_SECONDS` | How long a tool call waits for your click before saying "still waiting" (45) |
| `DISABLED_TOOLS` | Tools for Dolibarr modules you do not use (purchasing and projects are off by default) |
| `DOLIBARR_API_KEY` | Only if your client passes the key itself instead of the stored one |

## What protects you, and what does not

- No confirm tool exists. The page's address is random, goes only to your browser and is never shown to the assistant.
- After your click the rules are checked again; if the records changed meanwhile, nothing happens.
- An assistant that can also **control your screen or mouse** could click the page. Do not give it that together with
  these tools.
- An assistant that can **read files on this computer** could read this folder, which holds your encrypted key and the
  secret that opens it. Keep the folder where the assistant has no access.
- Use `https` for a Dolibarr on another computer.

## Limits

- One person per installation, on your own computer (stdio). There is no shared network server.
- One change waits at a time.
- Actions above your role's money limit need a second person: use the voice panel for those.
