"""R3: what the assistant may never do. Those operations have no tool, so they could not run anyway; this answers them plainly
and without asking the model. shortcut: a word list; Phase F replaces it with the fuller destructive-intent check."""

from __future__ import annotations

import re

# many records at once, or kinds the assistant never deletes; one draft, contact, line or calendar entry goes to delete_record
_THINGS = r"(all|everything|every|orders|invoices|quotes|customers?|compan(y|ies)|products|contacts|records|payments?|users?|projects?|events|database|data)"
_FORBIDDEN = (
    re.compile(rf"\b(delete|erase|wipe|purge|destroy|remove|drop|get rid of|throw away|clear out)\b.*\b{_THINGS}\b"),
    re.compile(r"\b(change|reset|set|give|grant|revoke|take away|create|add)\b.*\b(password|permissions?|admin rights?|access rights?|user account)\b"),
    re.compile(r"\b(disable|enable|install|uninstall|reconfigure)\b.*\b(modules?|settings?|configuration)\b"),
    re.compile(r"\b(change|edit|reset|update)\b.*\b(settings?|configuration)\b"),
)
R3_MESSAGE = "I can't do that through this assistant: bulk deletes, customers, payments, users, permissions and settings are only done on the normal Dolibarr screen."


def is_forbidden(text: str) -> bool:
    said = text.lower()
    if said.startswith(("add a note", "note ", "add note")):  # the words of a note are content, not a command
        return False
    return any(p.search(said) for p in _FORBIDDEN)
