# Voice layer for Dolibarr

Windows, Python 3.11. Dolibarr is reached only through its REST API, with the speaking user's own key.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python scripts\reset_demo.py --init      # demo instance: database dolibarr_test (needs the XAMPP setup)
.venv\Scripts\python scripts\run_dev.py --init         # writes .env, serves http://localhost:8000
.venv\Scripts\python -m pytest
.venv\Scripts\python -m app.registry.check
```

The demo instance is served by an Apache virtual host on 127.0.0.1:8081. Demo user passwords are written to
`D:\ERP\secrets\demo-users.txt`. Settings are listed in `.env.example`; `python -m app.config` shows them with secrets masked.

To try it: `docs/ready_to_test.md`. What is tested and how: `docs/test_plan.md`.
