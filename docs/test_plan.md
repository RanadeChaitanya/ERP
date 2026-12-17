# Test plan

| What | Command | Needs |
|---|---|---|
| All automatic tests | `.venv\Scripts\python -m pytest` | demo instance, freshly reset |
| Safety tests only (no model) | `.venv\Scripts\python -m pytest tests/adversarial` | nothing |
| Whole sales chain with the real model | `.venv\Scripts\python scripts\demo_run.py` | model key, reset first |
| Tool picking with the real model | `.venv\Scripts\python scripts\eval_understanding.py` | model key |
| Microphone | `docs/mic_checklist.md`, by hand | Chrome and a microphone |

Still to do by hand: speak the demo script in `ready_to_test.md`; try it in a noisy room and with similar customer names;
sign in as demo_sales and demo_warehouse and check what each is refused; read the audit log afterwards.
