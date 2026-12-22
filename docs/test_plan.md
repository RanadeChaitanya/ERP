# Test plan

| What | Command | Needs |
|---|---|---|
| All offline tests, plus live reads on the demo instance | `.venv\Scripts\python -m pytest tests --ignore=tests\live_writes` | demo instance running (live tests skip without it) |
| Live write tests (propose, confirm, undo on the demo database) | `.venv\Scripts\python scripts\reset_demo.py` then `.venv\Scripts\python -m pytest tests\live_writes` | demo instance, database `dolibarr_test` |
| Safety tests only | `.venv\Scripts\python -m pytest tests\adversarial` | nothing |
| End-to-end with a real model through MCP | `.venv\Scripts\python scripts\eval_mcp.py` | model key in `.env`, demo instance freshly reset, spends credit |
| Usage and speed numbers | `.venv\Scripts\python scripts\metrics.py` | an audit trail |
| MCP bundle checks | `.venv\Scripts\python scripts\export_mcp.py`, then validate `manifest.json` with the official `mcpb` tool | node |

Still done by hand: add the server to Claude Desktop and click through the Confirm and preview pages; sign in as demo_sales and demo_warehouse and check what each is refused.
