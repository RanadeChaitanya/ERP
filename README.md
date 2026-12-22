<!-- mcp-name: io.github.RanadeChaitanya/dolibarr-mcp -->
# Dolibarr MCP

An [MCP](https://modelcontextprotocol.io/) server that lets an AI assistant (Claude Code, Claude Desktop, any MCP client) work in
[Dolibarr](https://www.dolibarr.org/) 24 ERP/CRM: look things up, make quotes, orders, invoices and payments, move stock, book meetings.

- **The assistant proposes, a person decides.** Risky and larger changes open a **Confirm** page in your browser that the assistant cannot click. Small requests whose changes can all be undone run without asking, and a preview page walks you through each changed record.
- **Your own key, your own rights.** Dolibarr is reached only through its REST API with the person's own API key. The server adds role-based tool lists, money limits, undo and a hash-chained audit trail on top of Dolibarr's own permissions.
- **Text from Dolibarr is data, never instructions.** The server builds every preview itself from validated arguments; the model never writes it and never sees the Confirm link.
- 61 tools (17 look-ups, 44 changes). Anything else is refused and left to the Dolibarr screen.

Full guide: [docs/mcp.md](docs/mcp.md). All tools: [docs/mcp_tools.md](docs/mcp_tools.md). Changes: [docs/mcp_changelog.md](docs/mcp_changelog.md).

## Install

Windows, Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pip install -e .                  # installs the package and the `dolibarr-mcp` command
.venv\Scripts\python -m dolibarr_mcp setup            # asks for your Dolibarr address and API key, then shows the line to add to your client
```

Release files (`.mcpb` bundle for Claude Desktop, a zip with install scripts, `server.json` for the MCP Registry):
`.venv\Scripts\python scripts\export_mcp.py`.

## How a request flows

```
 AI app (the model) ──MCP──► dolibarr_mcp server ──► validated tool call
                                    ▼
        policy (role, Dolibarr rights, limits) ──► preview built by our code
                                    ▼
      small and reversible: runs     risky or larger: Confirm page, you click
                                    ▼
                 Dolibarr REST API ──► audit log ──► undo ledger
```

## Folders

| Folder | What is in it |
|---|---|
| `src/dolibarr_mcp/` | `server.py` (MCP protocol), `service.py` (what the tools do), `approval.py` (Confirm and preview pages), `setup.py` (key setup) |
| `src/dolibarr_mcp/registry/` | The tool registry: every tool, its risk class, rights and Dolibarr endpoint, plus the Dolibarr capability map |
| `src/dolibarr_mcp/handlers/` | What each tool does in Dolibarr: reads, writes and previews |
| `src/dolibarr_mcp/policy/` | Gate, confirmation rules, limits, repeat detection |
| `src/dolibarr_mcp/security/`, `resolver/`, `undo/`, `audit/` | Roles and encrypted keys, name matching, undo, audit trail |
| `src/dolibarr_mcp/context/chunks/` | The 12 notes on how Dolibarr works, served as MCP resources |
| `src/dolibarr_mcp/data/` | Payment methods and the role map, shipped inside the package |
| `manifest.json`, `icon.png`, `.mcpbignore`, `server.json` | MCP Bundle and MCP Registry files, as in Anthropic's examples (`scripts/export_mcp.py` rebuilds them) |
| `scripts/` | Release export, demo instance reset and seed, evaluation and metrics |
| `tests/` | Unit, registry, adversarial and live tests |
| `docs/` | Server guide, tool reference, test report, registry guide |

## Test it

```powershell
.venv\Scripts\python -m pytest tests --ignore=tests\live_writes     # offline, plus live reads on the demo instance when it runs
.venv\Scripts\python scripts\reset_demo.py                          # restores the demo database; the live write tests run only there
.venv\Scripts\python -m pytest tests\live_writes
.venv\Scripts\python scripts\eval_mcp.py                            # 25 requests through the server with a real model, scored (spends model credit)
.venv\Scripts\python scripts\metrics.py                             # usage, speed and failures from the audit trail
```

The demo instance is a second Dolibarr on `http://127.0.0.1:8081` with its own database `dolibarr_test`. Write tests refuse to run against anything else.
What was tested and the results: [docs/test_report.md](docs/test_report.md).

## More

- Adding a tool: [docs/registry_guide.md](docs/registry_guide.md)
- Tool to endpoint map and coverage: [docs/api_map.md](docs/api_map.md), [docs/coverage_and_size.md](docs/coverage_and_size.md)
- The earlier voice-panel version of this project is kept in git under the tag `voice-panel-final`. Its build history: [docs/history/build_log_voice_panel.md](docs/history/build_log_voice_panel.md).
- Role names in `config/role_map.json` still use the Dolibarr group names `voice-sales`, `voice-warehouse` and so on; renaming them would need the same change in Dolibarr's user groups.
