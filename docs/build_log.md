# Build log

## Phase A: foundation, configuration, authentication, keys (2026-12-16)

### Built
`app/config.py`, `app/main.py`, `app/api/`, `app/security/` (auth, sessions, roles, keys, crypto), `app/observability/` (trace id, redacting JSON logs),
`app/dolibarr/` (client, errors, mappers), `scripts/` (run_dev, enroll_key, reset_demo, seed_demo_data, demo_setup.php), `config/role_map.json`, `requirements.lock`.

New dependencies: `pydantic-settings` (load and validate .env), `cryptography` (Fernet authenticated encryption and rotation), `ruff` (lint, format).
Sessions, CSRF, rate limiting and logging use the standard library.

### Verified (against Dolibarr 24.0.4)
- `POST /login` returns the user's own API key, needs `API_ENABLE_LOGIN_API`, and needs right `user.self.creer` if no key exists yet (api/class/api_login.class.php; live).
- `GET /users/info?includepermissions=1` returns rights as a nested object and groups in `user_group_list`; also password hash and salary, which the mapper drops.
- The rights table stores the proposals module as `propale`; the API reports both `propal` and `propale`.
- Missing right: Dolibarr answers 403 (live: `/orders` without rights, `/bankaccounts` without bank right).
- 350 tests pass (with the demo instance up). Demo reset took 22 s. Service started with uvicorn and answered /health.

### Decisions
- Login stores the returned key (encrypted), so users need no separate enrolment. `POST /me/key` and `scripts/enroll_key.py` exist for later single sign-on.
- A voice role needs BOTH a Dolibarr group and a right (`config/role_map.json`). No group, no tools.
- The lockout is per username, so someone who knows a username can lock it for 15 minutes.
- `/command`, `/confirm`, `/cancel` check session, CSRF and length, then answer 501 until phases B and D.
- `make_test_instance.py` became `reset_demo.py`; it refuses a database without the `VOICE_DEMO_DB` marker.

### Not verified / open
- `API_ENABLE_LOGIN_API` is ON only in `dolibarr_test`. The real `dolibarr` database has it off, so password sign-in does not work there until an admin turns it on.
- Sessions, lockout counters and rate limits are in memory: a restart clears them, and it is one process only. The Redis store is an interface only.
- No browser has used the cookie or CSRF flow yet (Phase C). Secure cookies on http://localhost rely on the browser treating localhost as secure.
- Older registry code was not reformatted or linted.
- **For phase D:** with `MAIN_USE_ADVANCED_PERMS` off, Dolibarr never grants `commande.order_advance.validate`. The registry's "require the stricter right either way" would block `validate_order` for everyone.
- First test run after installing packages took 7:53, the next 11 s. Cause not determined.
