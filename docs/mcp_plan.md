# Plan: the voice layer as an MCP server for Dolibarr

Written 2026-12-21. **Built the same day**; how to use it is in [mcp.md](mcp.md), what was verified is in build_log.md.
Changed from this plan: one approval mechanism, our own browser page, for safe and risky steps alike (no elicitation), so
it works in every client and does not trust the client to show a human the question. Phase 6 (network, OAuth) is not built.

## 1. Goal

Any MCP client (Claude Desktop, Claude Code, others) can work with Dolibarr through our tools, with the same safety
rules the voice panel has. The voice panel keeps working unchanged.

## 2. The one big difference

Today our code calls the model. In MCP the client's model calls us. So:

| Part | In the MCP server |
|---|---|
| Tool registry (57 enabled: 15 read, 15 safe writes, 27 risky) | Reused. It becomes the MCP tool list |
| Read and write handlers, name resolver | Reused as they are |
| Gate, rights, limits, preview, idempotency, undo, audit | Reused as they are |
| Dolibarr client, encrypted key store, voice roles | Reused |
| Orchestrator, DeepSeek adapter, context picker | Not used (the client has its own model) |
| Speech, web panel | Not used (stays for the voice app) |
| 12 context notes and tool cards | Become server instructions and MCP resources |

One code base, two front doors. New code goes in `app/mcp/`; nothing is copied.

## 3. Confirmation (the part that must be right)

Rule: **the model can never confirm.** There is no confirm tool.

1. A write tool only prepares: it runs the gate and builds the preview with our code.
2. The server asks the person, not the model:
   - **Elicitation** (the client shows our question in its own window) for safe steps.
   - **URL mode elicitation** (opens our approval page in the browser, with the Confirm button) for risky steps:
     money, stock, delete, merge, invoice validation.
3. A client with neither gets the preview and an approval link. Nothing is written until the person clicks there.
4. After approval the gate runs again on fresh data, as today.

**One Confirm per request.** MCP has no idea where a request begins or ends, so we add a `run_plan` tool: the model sends
the whole list of steps, the person sees the list once, safe steps run on that click, risky ones ask again. A warning or
a refusal stops the run and reports what is left. This is better than today, because the list is visible before it runs.

Limit to state honestly: with form elicitation we trust the client to show the question to a human. A client set to
auto-answer would defeat it. That is why risky steps use our own page.

## 4. Other design points

- **Transport:** stdio first (runs on this PC, one user). Streamable HTTP later (many users).
- **Identity:** stdio: one enrolled user's own Dolibarr key from the key store; roles worked out as today. HTTP: needs
  OAuth, so an authorization server has to be chosen. No admin key, no direct database access.
- **Tool list size:** about 33,000 characters of definitions (roughly 9,000 tokens). Offer only what the person's role
  allows, and a `DOLIBARR_MCP_TOOLSETS` setting to load fewer areas.
- **Untrusted text:** records come back wrapped as data, never as instructions.
- **Modules:** switched-off Dolibarr modules stay hidden (purchasing and projects today).
- **SDK:** the official `mcp` Python package (2.4.0 is the newest on pip here). New dependency, pinned.

## 5. Phases

Each ends with tests, a commit and a stop.

| Phase | Build | Done when |
|---|---|---|
| 0. Check | A 20-line server; test which elicitation modes Claude Desktop and Claude Code really support | A written table of what works. Decides section 3 |
| 1. Read only | `app/mcp/server.py`, the 15 read tools, key enrolment, instructions | "What is unpaid?" answers from the demo data in Claude Desktop |
| 2. Safe writes | The 15 reversible writes with confirmation, `undo_last` | Tests prove no write happens without a human approval, including a model that tries |
| 3. Plans | `run_plan` | The 20-task request runs with one click plus the risky ones; compare with the panel's 18 of 20 |
| 4. Risky writes | The 27 risky tools behind the approval page | Every one refuses without its own approval |
| 5. Install | A one-command setup and a short guide | A second PC connects from the guide alone |
| 6. Remote, only if needed | HTTP, OAuth, several users at once | Two users see only their own rights and undo only their own work |

Tests run only against the demo database (`dolibarr_test`).

## 6. Already out there

Several Dolibarr MCP servers exist, for example
[latinogino/dolibarr-mcp](https://lobehub.com/en/mcp/latinogino-dolibarr-mcp) and
[digitalfactorysn/mcp-dolibarr](https://www.dolibarr.org/forum/t/free-open-source-mcp-dolibarr-server-turn-claude-cursor-into-erp-experts/31115).
Their code and safety behaviour were not reviewed. What we would add is the guarded writing: previews, human approval,
limits, undo and audit.

## 7. Decisions needed

1. Only for you on this PC (stop after phase 5), or for other people over the network (phase 6)?
2. Which client matters most: Claude Desktop, Claude Code, or another?
3. Purchasing and projects: switch their tools on, or leave them off?

## Sources

- [MCP elicitation specification](https://modelcontextprotocol.io/specification/latest/client/elicitation)
- [URL mode elicitation proposal](https://modelcontextprotocol.io/seps/1036-url-mode-elicitation-for-secure-out-of-band-intera)
- [Python SDK elicitation guide](https://py.sdk.modelcontextprotocol.io/handlers/elicitation/)
