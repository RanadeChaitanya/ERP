"""What the MCP tools do, without the MCP library: list the tools, run a look-up, or take one or more changes past the
person's Confirm button. It reuses the registry, handlers, gate, preview, undo and audit of the voice app unchanged;
the only new idea is a Job, a change (or a list of changes) that waits for that button.

When it asks:
- A small request (up to DOLIBARR_MCP_NO_CONFIRM_STEPS steps) whose changes can all be undone runs without asking.
- A longer one asks once, showing the whole list; the safe steps after it run on that click (Actions.may_follow).
- Risky steps, warnings and undo always ask.
Afterwards the person can be walked through the Dolibarr page of each changed record (show_changes)."""

from __future__ import annotations

import contextvars
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from .approval import Approvals
from .config import Settings
from .dolibarr.client import DolibarrClient, DolibarrError
from .handlers.reads import run_read
from .handlers.writes import NeedsAnswer, Refused
from .policy import gate
from .policy.confirmation import Actions
from .registry.assemble import _data, _lean, _tools_of_sections
from .registry.export import model_tools
from .registry.map.generate import OUT
from .registry.models import RiskClass
from .registry.registry import load_registry
from .registry.roles import allowed
from .security.sessions import Session
from .urls import API, api_url

log = logging.getLogger("mcp")

MAX_STEPS = 30
BUSY = "A change is already waiting for the person's Confirm. Call check_approval to wait for it, or cancel_pending to drop it."


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict:
    """A tool that exists only for MCP (the rest come from the registry), in the same shape as those."""
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": properties, "required": required, "additionalProperties": False}}


EXTRA_TOOLS = [
    _tool("run_plan", "Use for a request with more than one change. Send every step at once, in order: at most one confirmation for the list, and "
          "risky steps ask again. In a later step, 'that quote', 'that order' or 'that invoice' means the last one made. Not for a single step.",
          {"steps": {"type": "array", "maxItems": MAX_STEPS, "items": {
              "type": "object", "properties": {"tool": {"type": "string"}, "arguments": {"type": "object"}},
              "required": ["tool", "arguments"], "additionalProperties": False}}}, ["steps"]),
    _tool("check_approval", "Wait for, and report, the change that is waiting for the person's Confirm. Not for looking up records.", {}, []),
    _tool("cancel_pending", "Drop the change that is waiting for the person's Confirm. Not for undoing a change already made.", {}, []),
    _tool("show_changes", "Open a preview that walks the person through the Dolibarr page of each record changed since the last preview. Call it once "
          "after the changes of a request made with single tools; run_plan opens it itself. Not for showing lists or look-ups.", {}, []),
    _tool("undo_last", "Undo the last change this assistant made. The person confirms it first. Not for changes made on the Dolibarr screens.", {}, []),
]


@dataclass
class Job:
    done: list[str] = field(default_factory=list)
    waiting: str = ""  # the preview that is waiting for the click
    finished: threading.Event = field(default_factory=threading.Event)


@dataclass(frozen=True)
class Change:
    entry_id: int  # its line in the undo ledger, so an undone change leaves the preview
    text: str
    url: str


def _say(value) -> str:
    """One argument value, readable by a person: [{'product': 'Pump', 'qty': 2}] -> 'product Pump, qty 2'."""
    if isinstance(value, dict):
        return ", ".join(f"{k.replace('_', ' ')} {_say(v)}" for k, v in value.items())
    if isinstance(value, list):
        return "; ".join(_say(v) for v in value)
    return str(value)


def _step_line(number: int, tool: str, args: dict) -> str:
    details = ", ".join(f"{k.replace('_', ' ')}: {_say(v)}" for k, v in args.items())
    return f"{number}. {tool.replace('_', ' ')}" + (f" ({details})" if details else "")


class Service:
    """One person, one process. `session` carries who they are; `client` carries their own Dolibarr key."""

    def __init__(self, settings: Settings, client: DolibarrClient, session: Session, actions: Actions, approvals: Approvals):
        self.s, self.client, self.session, self.actions, self.approvals = settings, client, session, actions, approvals
        self.registry = load_registry()
        self.job: Job | None = None
        self.unseen: list[Change] = []  # changed records not yet shown in a preview
        self._lock = threading.Lock()
        self.tools = self._offered()

    # ---- which tools

    def _offered(self) -> list[dict]:
        """Deny by default: enabled, not switched off, allowed for this person's role, and in a chosen toolset."""
        names = {t.name for t in self.registry.list(callable_only=True)} - set(self.s.disabled_tools)
        names = {n for n in names if any(allowed(r, n) for r in self.session.roles)}
        wanted = [w.strip() for w in self.s.dolibarr_mcp_toolsets.split(",") if w.strip()]
        if wanted:
            overview = (OUT / "overview.txt").read_text(encoding="utf-8")
            areas = [line[2:].split(":")[0] for line in overview.splitlines() if line.startswith("- ") and "tools:" in line]
            if unknown := sorted(set(wanted) - set(areas)):
                raise ValueError(f"Unknown toolset {unknown}. Choose from: {', '.join(areas)}")
            keep, listed = _tools_of_sections(overview, wanted)
            names = {n for n in names if n in keep or n not in listed}  # a tool no area lists is a general look-up
        out = []
        for t in model_tools(self.registry):
            f = _lean(t)["function"]
            if f["name"] in names:
                code = self.registry.get(f["name"]).code
                out.append({"name": f["name"], "description": f["description"], "inputSchema": f["parameters"],
                            "read_only": code.risk_class is RiskClass.R0, "destructive": code.risk_class is RiskClass.R2, "idempotent": code.idempotent})
        for t in EXTRA_TOOLS:  # hints for the client's UI only; the Confirm page does not depend on them
            out.append(dict(t, read_only=t["name"] == "check_approval", destructive=t["name"] in ("run_plan", "undo_last"), idempotent=t["name"] == "check_approval"))
        return out

    def _known(self, tool: str) -> bool:
        return any(t["name"] == tool for t in self.tools) and tool in self.registry

    # ---- the one entry point

    def call(self, name: str, args: dict) -> str:
        """One tool call, timed and written to the audit trail (the numbers behind scripts/metrics.py)."""
        began = time.monotonic()
        try:
            return self._dispatch(name, args)
        finally:
            ms = round((time.monotonic() - began) * 1000)
            self._note("call", tool=name, ms=ms)
            log.info("tool call", extra={"fields": {"tool": name, "ms": ms}})

    def _dispatch(self, name: str, args: dict) -> str:
        """Run one tool call and return the text the model reads. Changes go through _start; look-ups answer at once."""
        if name == "check_approval":
            return self._report(self.job) if self.job else "Nothing is waiting."
        if name == "cancel_pending":
            if not self.job or self.job.finished.is_set():
                return "Nothing is waiting."
            self.approvals.cancel_all()
            return self._report(self.job)
        if name == "show_changes":
            return "The preview is open in the person's browser." if self._preview() else "No changed record to show."
        if name == "undo_last":
            return self._start(self._undo)
        if name == "run_plan":
            steps = args.get("steps")
            if not isinstance(steps, list) or not 0 < len(steps) <= MAX_STEPS or not all(
                    isinstance(x, dict) and isinstance(x.get("tool"), str) and isinstance(x.get("arguments"), dict) for x in steps):
                return f"Send 1 to {MAX_STEPS} steps, each with a tool name and its arguments."
            plan = [(x["tool"], x["arguments"]) for x in steps]
            if unknown := [t for t, _ in plan if not self._known(t)]:
                return f"Nothing was done. Not available: {', '.join(unknown)}."
            return self._start(lambda job: self._run(job, plan))
        if not self._known(name):
            return "That is not available. Use the normal Dolibarr screen."
        if self.registry.get(name).code.risk_class is RiskClass.R0:
            return self._read(name, args)[1]
        return self._start(lambda job: self._run(job, [(name, args)]))

    # ---- look-ups

    def _read(self, tool: str, args: dict) -> tuple[bool, str]:
        """(worked, text). Record text is wrapped as data so it is never taken as an instruction."""
        self.client.recent = self.actions.recent.setdefault(self.session.session_id, {})
        decision = gate.evaluate(self.registry, tool, args, roles=self.session.roles, rights=self.session.rights, settings=self.s)
        self._note("tool", tool=tool, args=args, outcome=decision.verdict)
        if decision.verdict != "allow_read":
            return False, decision.message
        try:
            out = run_read(self.client, tool, args)
        except NeedsAnswer as q:
            return False, "\n".join([str(q), *[f"- {c}" for c in q.choices]])
        except Refused as e:
            return False, str(e)
        except DolibarrError as e:
            return False, e.user_message
        link = self._page(out.link) if out.link else ""
        return True, _data(tool, out.data or out.screen) + (f"\nOpen: {link}" if link else "")

    def _page(self, path: str) -> str:
        """A Dolibarr screen's full address, from its path."""
        return api_url(str(self.s.dolibarr_base_url)).removesuffix(API) + path

    def _preview(self) -> bool:
        changes, self.unseen = self.unseen, []
        if changes:
            self.approvals.show([(c.text, c.url) for c in changes])
        return bool(changes)

    # ---- changes

    def _start(self, work) -> str:
        """Run a change in its own thread, so a tool call can return "still waiting" while the person has not clicked."""
        with self._lock:
            if self.job and not self.job.finished.is_set():
                return BUSY
            job = self.job = Job()

        def run() -> None:
            try:
                work(job)
            except Exception:  # a thread's error would otherwise vanish and look like it is still waiting
                log.exception("job failed")
                job.done.append("Something went wrong. Check in Dolibarr before asking again.")
            finally:
                job.waiting = ""
                job.finished.set()

        # copy_context: the job keeps the trace id of the call that started it
        threading.Thread(target=contextvars.copy_context().run, args=(run,), daemon=True).start()
        return self._report(job)

    def _report(self, job: Job) -> str:
        """Wait a while for the job, then say what was done and, if it is not finished, what is waiting."""
        job.finished.wait(self.s.dolibarr_mcp_wait_seconds)
        done = "\n\n".join(job.done)
        if job.finished.is_set():
            return done
        waiting = ("A Confirm page is open in the person's browser. Nothing more happens until they click there; you cannot confirm for them. "
                   f"Call check_approval to wait.\n\nWaiting: {job.waiting}")
        return f"{done}\n\n{waiting}" if done else waiting

    def _note(self, kind: str, **detail) -> None:
        if self.actions.audit:
            self.actions.audit.append(kind, self.session.user_id, self.session.login, via="mcp", **detail)

    def _ask(self, job: Job, text: str, code: str | None = None) -> tuple[bool, str]:
        """Show the Confirm page. (True, typed code) on yes; (False, what to tell the model) otherwise."""
        job.waiting = text
        began = time.monotonic()
        ask = self.approvals.ask(text, self.s.confirm_ttl_seconds, code)
        job.waiting = ""
        self._note("yes" if ask.answer == "yes" else "no", answer=ask.answer or "timeout", wait_ms=round((time.monotonic() - began) * 1000))
        if ask.answer == "yes":
            return True, ask.typed
        return False, "No answer in time. Nothing more was done." if ask.answer is None else "Cancelled. Nothing more was done."

    def _run(self, job: Job, plan: list[tuple[str, dict]]) -> None:
        """Carry out the steps in order, stopping at the first one that cannot go ahead, and say what is left."""
        approved, sid = False, self.session.session_id
        for i, (tool, args) in enumerate(plan):
            stopped = None
            if self.registry.get(tool).code.risk_class is RiskClass.R0:
                worked, text = self._read(tool, args)
                job.done.append(text)
                stopped = None if worked else i
            else:
                self.client.recent = self.actions.recent.setdefault(sid, {})
                reply = self.actions.propose(self.session, self.client, tool, args)
                self._note("tool", tool=tool, args=args, outcome="previewed" if reply.token else reply.kind)
                if not reply.token:  # a question, or refused by the rules or by Dolibarr
                    job.done.append("\n".join([reply.screen, *[f"- {c}" for c in reply.choices]]))
                    stopped = i
                else:
                    code = None
                    safe = self.actions.may_follow(sid, reply.token)  # no warning, code or second person, and not risky
                    small = safe and len(plan) <= self.s.dolibarr_mcp_no_confirm_steps and self.registry.get(tool).code.risk_class is RiskClass.R1
                    if small or (approved and safe):
                        self._note("auto_yes", why="small request" if small else "same confirm")
                    else:
                        rest = [_step_line(n, t, a) for n, (t, a) in enumerate(plan[i + 1:], i + 2)]
                        more = ("\n\nAfter this, these run on the same Confirm. Anything that moves money or stock, deletes, or cannot be "
                                "undone asks again:\n" + "\n".join(rest)) if rest and not approved else ""
                        yes, typed = self._ask(job, reply.screen + more, reply.challenge)
                        if not yes:
                            self.actions.cancel(self.session, reply.token)
                            job.done.append(typed)
                            stopped = i
                        approved, code = yes, typed or None
                    if stopped is None:
                        result = self.actions.confirm(self.session, self.client, reply.token, code)
                        job.done.append(result.screen + (" (Small and reversible, so not asked. undo_last reverses it.)" if small else ""))
                        if result.kind == "done" and result.link:
                            entry = self.actions.ledger.last_for(self.session.user_id)
                            self.unseen.append(Change(entry.entry_id if entry else 0, result.screen, self._page(result.link)))
                        if result.kind != "done":
                            if result.token:  # a wrong code or a second approver is needed: not possible from here
                                self.actions.cancel(self.session, result.token)
                                job.done.append("This could not be completed here. Nothing was done for this step.")
                            stopped = i
            if stopped is not None:
                if len(plan) > 1:
                    job.done.append("Not done:\n" + "\n".join(_step_line(n, t, a) for n, (t, a) in enumerate(plan[stopped:], stopped + 1)))
                break
        if len(plan) > 1 and self._preview():
            job.done.append("A preview of the changed records is open in the person's browser.")

    def _undo(self, job: Job) -> None:
        """Undo is a change like any other, so it needs its own click."""
        entry = self.actions.ledger.last_for(self.session.user_id)
        if entry is None:
            job.done.append("There is nothing to undo.")
            return
        what = f"Undo your last change: {entry.tool.replace('_', ' ')} ({entry.record_type} {entry.record_id}), made {entry.created_at.astimezone():%d %b %H:%M}."
        yes, text = self._ask(job, what)
        if not yes:
            job.done.append(text)
            return
        if self.actions.ledger.last_for(self.session.user_id) != entry:  # the voice panel shares the list
            job.done.append("Another change was made meanwhile. Nothing was undone. Ask again.")
            return
        result = self.actions.undo(self.session, self.client)
        self._note("undo", result=result.kind)
        if result.kind == "done":
            self.unseen = [c for c in self.unseen if c.entry_id != entry.entry_id]
        job.done.append(result.screen)


def make_session(settings: Settings, client: DolibarrClient, role_map: dict) -> Session:
    """Who the stored key belongs to, with the same voice roles the panel would give them."""
    from .security.auth import identity_for
    from .security.roles import voice_roles

    who = identity_for(client)
    roles = voice_roles(who, role_map)
    if not roles:
        raise ValueError(f"{who.login} has no voice role. Add the user to a voice group in Dolibarr (see src/dolibarr_mcp/data/role_map.json).")
    forever = datetime.now(UTC) + timedelta(days=3650)  # the process is the session
    return Session("mcp-" + secrets.token_hex(8), who.user_id, who.login, who.display_name, roles, who.rights, "", forever)
