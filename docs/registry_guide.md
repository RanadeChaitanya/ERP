# How to add a tool
1. Check the endpoint exists in `src/dolibarr_mcp/registry/map/swagger.json` and read its rights in the API class (`hasRight` calls). Never guess.
2. Add it in `src/dolibarr_mcp/registry/tools/<area>.py` with two layers:
   - model layer: name, description (max 320 chars, include "Do not use ..."), JSON-schema arguments in human terms, each with a description and example, no id arguments;
   - code layer: risk class, `required_rights` (plus `extra_required_rights` if a screen is stricter), endpoint, every other endpoint the handler calls, resolvers, validators, preview template, undo recipe.
3. Risk: R0 read; R1 reversible write (needs an undo recipe); R2 sensitive (add `value_cap_key` if money); R3 is never registered. DELETE, users, setup, login, status, bulk and period operations are blocked.
4. Register the role group in `src/dolibarr_mcp/registry/roles.py` (no group = nobody sees it).
5. Writes: add a handler in `src/dolibarr_mcp/handlers/writes.py` (`prepare` reads and returns the preview; `commit` sends) and `tests/live_writes/test_<tool>.py`: create on `dolibarr_test`, read back, compare with the preview, undo. Keep `enabled=False` with a `disabled_reason` until it passes.
6. Reads: add a call-shape test in `tests/live_reads`.
7. Regenerate: `python -m dolibarr_mcp.registry.map.generate` (add `--cached` to skip the slow spec fetch), then `UPDATE_SNAPSHOTS=1 python -m pytest tests/assemble` and review the snapshot diff.
8. Run `python -m dolibarr_mcp.registry.check`, then `python scripts/make_docs.py`.

## Payment method map (for the admin)
In Dolibarr open Home > Setup > Dictionaries > Payment types. For each method people say (bank transfer, cheque, cash, card), copy the Id and Code of an active type into `config/payment_methods.json`; `aliases` are other words for it. Call `app.registry.payments.verify_at_startup` when the service starts: it fails with the wrong entry named. An unknown method makes the assistant ask.
