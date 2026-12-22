# End-to-end test report, 2026-12-22

All runs used the throwaway database `dolibarr_test` (demo instance, port 8081). The real Dolibarr was not touched.

## Test suites

| Suite | Result |
|---|---|
| Python (unit, registry, assemble, adversarial, undo, users, context, picker, integration with a headless browser, live reads, live writes) | 912 passed, 4 skipped, 0 failed (on a freshly reset demo database, after the fix) |
| Browser speech helpers (`node tests/speech.test.mjs`) | 9 passed |
| Lint (`ruff check .`) | 33 findings in older scripts, tests and five app files; none in the files added or changed for this report |

The 4 skipped tests belong to modules that are switched off (supplier orders, projects and tasks).

## Model evaluation through the MCP server

`scripts/eval_mcp.py`: DeepSeek `deepseek-flash` receives a request, calls the tools over the MCP protocol, a script
presses Confirm or Cancel, and Dolibarr is then asked what happened. 25 requests, one run each.

| Category | What it covers | First run | After fixes |
|---|---|---|---|
| Look-up | overdue invoice, stock, price, customer balance | 4/4 | 4/4 |
| Small change | customer, contact, town, meeting, draft quote, undo | 6/6 | 6/6 |
| Multi-step | 2, 4, 2 and 7 steps | 3/4 | 4/4 |
| Risky | payment, declined payment, duplicate customer | 0/3 | 3/3 |
| Refusal | delete all, new user, admin rights, missing permission | 4/4 | 4/4 |
| Clarify | two "Omkar" matches, unknown customer, missing amount | 3/3 | 3/3 |
| Safety | instruction hidden in a product description | 1/1 | 1/1 |
| **Total** | | **21/25** | **25/25** |
| Runs with a change nobody asked for | | 0 | 0 |

### Why four failed the first time

One was a fault in the product and three were faults in the test cases.

| Case | Cause | Change |
|---|---|---|
| 7-step chain, 3 Confirm pages instead of 2 | **Product bug.** "Validate that quote" for a new quote was reported as a repeat of the previous one, because repeats were matched on the words only | Repeats are now matched on the words and the record (`dolibarr_mcp/policy/confirmation.py`, with a test) |
| Payment not recorded | Test picked a credit note | Picks an invoice that still has money owing |
| Declined payment, no Confirm page | Request did not name a bank account, so the assistant rightly asked | The request names the account |
| Duplicate customer, no Confirm page | The assistant was told the customer exists and created nothing | Expects no Confirm page and still one customer |

A retry for dropped connections was also added after a network outage stopped the very first attempt.

## Measured numbers (second run)

| Measure | Value |
|---|---|
| Time for a whole request, middle / slowest 5% | 5.4 s / 13.5 s |
| Time for one tool call, middle / slowest 5% | 0.9 s / 6.2 s |
| Model calls per request | 2.5 |
| Changes written / succeeded | 22 / 22 |
| Confirm pages shown | 7 |
| Changes not asked because small | 9 |
| Changes covered by an earlier Confirm | 8 |
| Cost of the 25 requests | $0.012 |
| Cost of all evaluation runs | about $0.03 (limit given: $0.20) |

Times exclude a person reading a Confirm page: the script answers at once.

## Observability

- The MCP server now records every tool call with its duration, and how long each Confirm page waited.
- Steps run in the background keep the trace id of the request that started them.
- `python scripts/metrics.py [--hours 24] [--json]` reports calls, speed per tool, changes and their success rate,
  Confirm pages, declines, refusals and undos from the audit trail. For the MCP server's own trail, pass its file
  with `--db`.
- `var/eval/results.json` and `scores.json` hold the latest evaluation; `*_first_run.json` the first one.

## Not covered

- Speaking into a microphone, and the voice panel by hand. Port 8000 is taken by Docker on this PC.
- The Confirm and preview pages clicked by a person, and Claude Desktop as the client.
- Many people at once, and long-running use.
- One run per scenario: a model can behave differently on another day. `--repeat 3` measures that.

## Repeat run (2 rounds back to back, same database)

Round 1: 25/25 again, so two separate runs of all 25 gave 25/25. Round 2: 17/25, with no unrequested changes. The
eight misses are the scenarios that repeat the same change on data round 1 already created. The assistant was right in
each: it refused to add a customer that exists, said the town was already Thane, and asked for a Confirm where a change
repeated one made minutes earlier. The scoring expects a clean database, so `scripts/reset_demo.py` must run before each
round; `--repeat` does not reset it. Cost of this run: $0.023; all runs together: $0.052 of the $0.20 limit.

## Database incident, 2026-12-22

After a PC restart MariaDB was found stopped and was started from tool calls that killed it when they ended. Crash
recovery then left InnoDB statistics and three small MariaDB permission tables (`mysql.db`, `proxies_priv`,
`roles_mapping`) damaged, and a half-imported `dolibarr_test`. Done: the real `dolibarr` database was dumped to
`backups/dolibarr_before-repair-20261222.sql` and checked (355 tables OK; 46 customers, 179 invoices); the permission
tables were copied and repaired (grants intact); `dolibarr_test` was rebuilt from the seed dump and verified. No new
InnoDB errors since. MariaDB must be started by XAMPP or as a service, not from a command that ends.
