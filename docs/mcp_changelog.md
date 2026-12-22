# Changelog

All notable changes to the Dolibarr MCP server. Versions follow [Semantic Versioning](https://semver.org/).

## 0.1.0 (not yet released)

### Added

- MCP server over stdio with the Dolibarr look-up and change tools, filtered by the person's role.
- Confirm page in the browser for risky and larger changes; `run_plan`, `check_approval`, `cancel_pending`, `undo_last`.
- Tool titles and read-only, destructive and idempotent hints.
- Small reversible requests run without a Confirm; `show_changes` previews the changed records page by page.
- Release files: MCP Bundle (`.mcpb`), `server.json` for the MCP Registry, and a zip with install scripts.

## Project restructure (2026-12-22)

- The project is now MCP only. The voice panel, speech, orchestrator, web UI and Dolibarr voice module were removed (kept in git under the tag `voice-panel-final`).
- The Python package is `dolibarr_mcp` (was `app`, with the server in `app/mcp`). Start it with `python -m dolibarr_mcp`.
- Settings and dependencies for speech, web login and sessions were removed (`SESSION_SECRET` is no longer needed).
- Standard layout: code under `src/dolibarr_mcp/`, an installable package with a `dolibarr-mcp` command, `manifest.json`, `icon.png` and `.mcpbignore` at the project root, payment methods and role map inside the package (`src/dolibarr_mcp/data/`), and `~/.dolibarr-mcp` as the state folder of an installed copy. `run_mcp.py` is gone: use `python -m dolibarr_mcp` or `dolibarr-mcp`.
