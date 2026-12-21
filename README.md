# Voice layer for Dolibarr

Talk to Dolibarr 24 (ERP/CRM) by voice or text. You say "make a quote for Sharma Traders for three kits"; the assistant picks the right action, shows an exact preview, and changes Dolibarr only after you click **Confirm**. One click covers the whole request: the safe steps after it run on their own, while money, stock, deleting, merging and validating an invoice each ask again, as does any step with a warning.

- Windows, Python 3.11. Speech recognition (Whisper) and speech output (Piper) run on this computer.
- Dolibarr is reached **only through its REST API**, with the speaking user's own key. No Dolibarr file is changed except one added module that shows the panel.
- 61 tools (17 look-ups, 44 changes) cover customers, contacts, products and stock, quotes, orders, invoices, payments, bank, warehouses, calendar and reports. Anything else is refused and left to the Dolibarr screen.

## How a request flows

```
 microphone / typing ──► web panel ──► FastAPI service
                                          │
              Whisper (speech to text)  ◄─┤
                                          ▼
   orchestrator ──► model (DeepSeek, tool calls only) ──► validated tool call
                                          ▼
   policy gate (role, Dolibarr rights, limits) ──► preview built by our code
                                          ▼
          you click Confirm ──► Dolibarr REST API ──► audit log (hash-chained)
```

The model only proposes tool calls. It never runs anything, never sees keys, and never writes the preview. Text stored in Dolibarr is treated as data, not instructions. A spoken "yes" never confirms a change.

## Folders

| Folder | What is in it |
|---|---|
| `app/api`, `app/security` | Routes, login, sessions, encrypted per-user Dolibarr keys |
| `app/orchestrator`, `app/llm` | Request lifecycle, context for the model, model adapters (DeepSeek, OpenRouter, local) |
| `app/registry` | The tool registry: every tool, its risk class, rights and Dolibarr endpoint; the Dolibarr capability map |
| `app/handlers` | What each tool does: reads, writes and previews (`sales.py`, `office.py`, `writes.py`, `reads.py`) |
| `app/policy` | Gate, confirmation protocol, limits, idempotency |
| `app/resolver`, `app/undo`, `app/audit` | Name matching, undo, audit log and viewer |
| `app/speech`, `web/` | Local speech engines and the browser panel (also shown inside Dolibarr) |
| `dolibarr-module/voice` | The small Dolibarr module that adds the Voice panel to its menu |
| `scripts/` | Demo reset and seed, run, model check, evaluations, demo runs |
| `tests/` | Unit, registry, policy, adversarial and live tests |
| `docs/` | Plan, build log, to-do list, test plan, demo script |

## Run it

Already set up? One command starts the database, Dolibarr, the demo instance and the panel, and checks each one: `powershell -File scripts\start_all.ps1`.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python scripts\reset_demo.py --init     # demo instance on http://127.0.0.1:8081 (database dolibarr_test)
.venv\Scripts\python scripts\run_dev.py --init        # writes .env and serves http://localhost:8000
```

Put your model key in `.env` as `LLM_API_KEY` (provider and model: `LLM_PROVIDER`, `LLM_MODEL`; see `.env.example`), then:

```powershell
.venv\Scripts\python scripts\check_model.py           # confirms the key and tool calling work
```

Demo users and passwords are written to `D:\ERP\secrets\demo-users.txt`. `python -m app.config` shows all settings with secrets masked. The speech models are downloaded to `models/` (not committed).

## Use it from an AI assistant (MCP)

The same tools, previews and Confirm rule, for Claude Code, Claude Desktop and other MCP clients: [docs/mcp.md](docs/mcp.md).
Build the release files (`.mcpb` bundle, zip, `server.json`) with `.venv\Scripts\python scripts\export_mcp.py`.

## Test it

```powershell
.venv\Scripts\python -m pytest tests\registry tests\unit tests\assemble tests\adversarial tests\undo tests\users tests\integration
.venv\Scripts\python scripts\reset_demo.py            # before the live write tests, which run only on dolibarr_test
.venv\Scripts\python -m pytest tests\live_writes
.venv\Scripts\python scripts\demo_run.py              # the typed demo script against the real model
.venv\Scripts\python scripts\demo_voice.py            # the same script by voice in Chrome
.venv\Scripts\python scripts\eval_mcp.py          # 25 requests through the MCP server, scored (spends model credit)
.venv\Scripts\python scripts\metrics.py           # usage, speed and failures from the audit trail
```

Write tests refuse to run against anything but the throwaway demo database.

## More

- Try it by hand: [docs/ready_to_test.md](docs/ready_to_test.md)
- What is tested and how: [docs/test_plan.md](docs/test_plan.md)
- What is built, decided and still to do: [docs/build_log.md](docs/build_log.md), [docs/todo.md](docs/todo.md)
- Adding a tool: [docs/registry_guide.md](docs/registry_guide.md)
