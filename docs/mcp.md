# Dolibarr MCP server

<!-- mcp-name: io.github.RanadeChaitanya/dolibarr-mcp -->

Work in [Dolibarr](https://www.dolibarr.org/) ERP from an AI assistant that speaks the
[Model Context Protocol](https://modelcontextprotocol.io/): Claude Desktop, Claude Code and others.

**Every change needs your click** on a Confirm page that opens in your browser. The assistant cannot click it for you.

## Features

- Customers, products, stock, quotes, orders, invoices, payments, bank accounts and agenda.
- Look-ups answer at once; changes show a preview first.
- `run_plan`: several steps confirmed once, with risky steps asking again.
- Undo, an audit trail, per-role tool lists and money limits.

Transport: stdio. Capabilities: tools and resources (12 notes on how each area of Dolibarr works).
The full list of tools is in [mcp_tools.md](mcp_tools.md).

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
claude mcp add --scope user dolibarr -- <folder>/.venv/Scripts/python.exe <folder>/run_mcp.py
```

For a client with a JSON config file:

```json
{
  "mcpServers": {
    "dolibarr": {
      "command": "<folder>/.venv/Scripts/python.exe",
      "args": ["<folder>/run_mcp.py"]
    }
  }
}
```

In a source checkout, run `python -m app.mcp setup` instead of the install script.

## Configuration

Set in the bundle's form, in `mcp.env` in the server's folder, or as environment variables.

| Variable | Default | Meaning |
|---|---|---|
| `DOLIBARR_BASE_URL` | `http://localhost` | Address of your Dolibarr (`/api/index.php` is added if missing) |
| `DOLIBARR_API_KEY` | none | Your key, if the client passes it. Otherwise the key stored by `setup` is used |
| `DOLIBARR_MCP_TOOLSETS` | empty (all) | Offer fewer areas, e.g. `sales_orders,invoices`. A wrong name lists the right ones |
| `DOLIBARR_MCP_WAIT_SECONDS` | `45` | How long a tool call waits for your click before saying "still waiting" |
| `DISABLED_TOOLS` | purchasing, projects | Tools for Dolibarr modules you do not use (a JSON list) |

## Security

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
| `No Dolibarr key` | Run `python -m app.mcp setup`, or set `DOLIBARR_API_KEY` |
| `has no voice role` | Add your user to a `voice-...` group in Dolibarr |
| `cannot start` with a connection error | Start Dolibarr and switch on its REST API module |
| No Confirm page appeared | A default web browser must be set; then ask again |

## Limits

- One person per installation, on your own computer. There is no shared network server.
- One change waits at a time.
- Actions above your role's money limit need a second person: use the voice panel for those.

## Development

```powershell
.venv\Scripts\python -m pytest tests\unit\test_mcp.py
```

```powershell
.venv\Scripts\python scripts\export_mcp.py
```

The second command rebuilds the bundle, the zip, `server.json` and the tool reference. The name and version are in
`app/mcp/__init__.py`. Changes are listed in [mcp_changelog.md](mcp_changelog.md).

## Publishing (not done)

`server.json` expects the bundle as an asset of a GitHub release tagged `v<version>` in a **public** repository. After
that, [`mcp-publisher`](https://modelcontextprotocol.io/registry/quickstart) logs in with GitHub and publishes it.
Choose a licence first; the project has none.
