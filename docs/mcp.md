# Dolibarr MCP server

<!-- mcp-name: io.github.RanadeChaitanya/dolibarr-mcp -->

Work in [Dolibarr](https://www.dolibarr.org/) ERP from an AI assistant that speaks the
[Model Context Protocol](https://modelcontextprotocol.io/): Claude Desktop, Claude Code and others.

**Risky and larger changes need your click** on a Confirm page that opens in your browser. The assistant cannot click it
for you. Small requests whose changes can all be undone run without asking.

## Features

- Customers, products, stock, quotes, orders, invoices, payments, bank accounts and agenda.
- Look-ups answer at once. So does a small request (up to 3 steps) whose changes can all be undone.
- `run_plan`: a longer request is confirmed once, with risky steps asking again.
- Changes preview: one page that walks you through the Dolibarr page of each changed record.
- Undo, an audit trail, per-role tool lists and money limits.

Transport: stdio. Capabilities: tools and resources (12 notes on how each area of Dolibarr works).
The full list of tools is in [mcp_tools.md](mcp_tools.md).

## When you are asked

| Request | Confirm page |
|---|---|
| Look-up | Never |
| Up to 3 steps, all reversible, no warning | Never |
| Longer list | Once, showing the whole list |
| Money, stock, bank, delete, merge, validating an invoice, or a warning (such as a possible duplicate) | Every time |
| Undo | Every time |

## Changes preview

After a `run_plan`, or when the assistant calls `show_changes`, a page opens that lists what changed. **Next change**
opens each record's Dolibarr page in one tab, one by one; **Back** goes to the one before. Sign in to Dolibarr in the
same browser. A deleted record has no page.

## Requirements

- Dolibarr with the **REST API module** switched on, reachable from this computer.
- Your Dolibarr user in at least one of these groups: `voice-sales`, `voice-warehouse`, `voice-accountant`,
  `voice-admin`, `voice-release-manager`, `voice-auditor` (create the group in Dolibarr if it is not there).
  The group decides which tools are offered; Dolibarr still checks your own permissions on every call.
- Your API key: Dolibarr, your user card, field "API key".

## Installation

### Claude Desktop (bundle)

Open `dolibarr-mcp-<version>.mcpb` with Claude Desktop (double-click, or Settings, Extensions). Fill in the Dolibarr
address and your API key. Claude Desktop installs the Python packages itself.

### Claude Code and other clients (zip)

Needs Python 3.11 or newer. Unzip `dolibarr-mcp.zip`, open a terminal in the folder, then:

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

(macOS or Linux: `sh install.sh`.) It makes a private Python environment, asks for the address and your key, checks
them, and prints the line that adds the server to your client:

```powershell
claude mcp add --scope user dolibarr -- <folder>/.venv/Scripts/python.exe -m dolibarr_mcp
```

For a client with a JSON config file:

```json
{
  "mcpServers": {
    "dolibarr": {
      "command": "<folder>/.venv/Scripts/python.exe",
      "args": ["-m", "dolibarr_mcp"]
    }
  }
}
```

In a source checkout, run `python -m dolibarr_mcp setup` instead of the install script.

## Configuration

Set in the bundle's form, in `mcp.env` (in the project folder, or `~/.dolibarr-mcp` for an installed copy), or as environment variables.

| Variable | Default | Meaning |
|---|---|---|
| `DOLIBARR_BASE_URL` | `http://localhost` | Address of your Dolibarr (`/api/index.php` is added if missing) |
| `DOLIBARR_API_KEY` | none | Your key, if the client passes it. Otherwise the key stored by `setup` is used |
| `DOLIBARR_MCP_TOOLSETS` | empty (all) | Offer fewer areas, e.g. `sales_orders,invoices`. A wrong name lists the right ones |
| `DOLIBARR_MCP_NO_CONFIRM_STEPS` | `3` | Longest request that runs unasked when all its changes can be undone. `0`: always ask |
| `DOLIBARR_MCP_WAIT_SECONDS` | `45` | How long a tool call waits for your click before saying "still waiting" |
| `DISABLED_TOOLS` | purchasing, projects | Tools for Dolibarr modules you do not use (a JSON list) |

## Security

- Unasked changes mean the assistant (or text it was tricked by) can make small reversible changes without you. It could
  also split a long job into small requests. Set `DOLIBARR_MCP_NO_CONFIRM_STEPS=0` to be asked for every change.
- No confirm tool exists. The page's address is random, goes only to your browser and is never shown to the assistant.
- After your click the rules are checked again; if the records changed meanwhile, nothing happens.
- An assistant that can also **control your screen or mouse** could click the page. Do not give it that together with
  these tools.
- An assistant that can **read files or settings on this computer** could get your key and skip the page. With the zip
  install, the encrypted key and the secret that opens it are in the server's folder.
- Use `https` for a Dolibarr on another computer. Your Dolibarr records are sent to the AI assistant you connect.

## Troubleshooting

| Message | What to do |
|---|---|
| `No Dolibarr key` | Run `python -m dolibarr_mcp setup`, or set `DOLIBARR_API_KEY` |
| `has no voice role` | Add your user to a `voice-...` group in Dolibarr |
| `cannot start` with a connection error | Start Dolibarr and switch on its REST API module |
| No Confirm page appeared | A default web browser must be set; then ask again |

## Limits

- One person per installation, on your own computer. There is no shared network server.
- One change waits at a time.
- Actions above your role's money limit need a second person, which this server does not support: use the Dolibarr screens for those.

## Development

```powershell
.venv\Scripts\python -m pytest tests\unit\test_mcp.py
```

```powershell
.venv\Scripts\python scripts\export_mcp.py
```

The second command rebuilds the bundle, the zip, `server.json` and the tool reference. The name and version are in
`src/dolibarr_mcp/__init__.py`. Changes are listed in [mcp_changelog.md](mcp_changelog.md).

## Publishing (not done)

`server.json` expects the bundle as an asset of a GitHub release tagged `v<version>` in a **public** repository. After
that, [`mcp-publisher`](https://modelcontextprotocol.io/registry/quickstart) logs in with GitHub and publishes it.
Choose a licence first; the project has none.
