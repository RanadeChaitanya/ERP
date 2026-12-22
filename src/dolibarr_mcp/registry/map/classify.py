"""One place that decides which Dolibarr operations are R3 (never callable through this assistant).

Used by the map generator and by the registry, so a tool can never be registered on a blocked operation.
"""
from __future__ import annotations

import re

# Whole areas that are never reachable through this assistant: users and permissions, configuration, authentication.
BLOCKED_RESOURCES = {
    "users": "users and permissions",
    "setup": "configuration",
    "login": "authentication",
    "status": "system status",
}
# Paths that touch accounting closure, bulk work, or raw files. None of these exist in the 24.0.4 spec today
# (checked), but the rule stays so a future spec cannot slip one in.
BLOCKED_PATH_PATTERN = re.compile(r"bulk|mass|closure|fiscalyear|accountancy|lockdate|period", re.IGNORECASE)
# Uploading or deleting files is not something a person can safely confirm through this assistant.
BLOCKED_METHOD_RESOURCE = {("POST", "documents"): "file upload", ("PUT", "documents"): "file change"}


# Making the PDF of an existing record writes one file beside it and uploads nothing: the one allowed call on documents.
BUILD_PDF = "/documents/builddoc"

# The only deletes the assistant may do, always with the on-screen code: drafts, contacts, calendar entries and draft lines.
DELETABLE = {"/orders/{id}", "/proposals/{id}", "/invoices/{id}", "/contacts/{id}", "/agendaevents/{id}", "/thirdparties/{id}", "/products/{id}", "/bankaccounts/{id}/lines/{line_id}", "/orders/{id}/lines/{lineid}", "/proposals/{id}/lines/{lineid}", "/invoices/{id}/lines/{lineid}"}


def resource_of(path: str) -> str:
    return path.strip("/").split("/")[0]


def blocked_reason(method: str, path: str) -> str | None:
    """Return why an operation is forbidden through this assistant, or None if it is not."""
    method = method.upper()
    res = resource_of(path)
    if method == "DELETE" and path not in DELETABLE:
        return "delete operations are never available through this assistant"
    if res in BLOCKED_RESOURCES:
        return f"{BLOCKED_RESOURCES[res]} is never available through this assistant"
    if (method, res) in BLOCKED_METHOD_RESOURCE and path != BUILD_PDF:
        return f"{BLOCKED_METHOD_RESOURCE[(method, res)]} is never available through this assistant"
    if BLOCKED_PATH_PATTERN.search(path):
        return "bulk, accounting-closure or period operations are never available through this assistant"
    return None
