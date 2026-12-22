"""Typed definitions for the tool registry.

A Tool has two layers. Only `ModelView` is ever shown to the model. `CodeOnlyConfig` is enforced by our code.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NAME_RE = re.compile(r"^[a-z]+(_[a-z0-9]+)+$")  # verb_noun, snake_case


class RiskClass(str, Enum):
    R0 = "R0"  # read
    R1 = "R1"  # reversible write
    R2 = "R2"  # sensitive write
    R3 = "R3"  # forbidden through this assistant: may appear in the map, can never be a tool


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Endpoint(Strict):
    method: Literal["GET", "POST", "PUT", "DELETE"]
    path: str  # as in the swagger spec, e.g. /orders/{id}/validate

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"


class Resolver(Strict):
    """Turns something a person says into a Dolibarr record id. Code-side only."""
    argument: str  # name in the model-facing schema; "lines[].product" for nested
    resource: str  # Dolibarr resource searched, e.g. thirdparties
    endpoint: Endpoint
    match_on: list[str]  # Dolibarr fields searched (sqlfilters)
    yields: str  # field passed to the write body, e.g. socid
    on_many: Literal["ask"] = "ask"  # never guess between several matches


class UndoRecipe(Strict):
    endpoint: Endpoint  # runs from our undo handler, never offered to the model
    id_from: str  # where the id comes from, e.g. result.id
    window_minutes: int = 10
    only_if: str  # guard that must still hold, e.g. "record is still a draft"


class ModelView(Strict):
    """The only part the model reads."""
    name: str
    description: str
    arguments: dict[str, Any]  # JSON Schema, plain values only

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not NAME_RE.match(v):
            raise ValueError(f"name {v!r} must be a snake_case verb phrase")
        return v


class CodeOnlyConfig(Strict):
    """Never exported to the model."""
    risk_class: RiskClass
    required_rights: list[str]  # "module.right" as Dolibarr hasRight() checks them
    extra_required_rights: list[str] = Field(default_factory=list)  # stricter than the API checks; the policy gate enforces them (can only narrow)
    disabled_reason: str = ""
    value_cap_key: str | None = None  # R2 only: name in config.R2_VALUE_CAPS the gate applies
    dolibarr_endpoint: Endpoint  # the call that does the work
    supporting_endpoints: list[Endpoint] = Field(default_factory=list)  # reads used by resolvers and validators
    resolvers: list[Resolver] = Field(default_factory=list)
    validators: list[str] = Field(default_factory=list)
    preview_template: str | None = None  # required for writes; rendered by our code
    undo_recipe: UndoRecipe | None = None
    idempotent: bool
    enabled: bool
    introduced_in_phase: int = Field(ge=1, le=6)
    status: Literal["callable", "planned"]
    notes: str = ""  # for reviewers: verification caveats

    @model_validator(mode="after")
    def _consistent(self) -> CodeOnlyConfig:
        if self.risk_class is RiskClass.R3:
            raise ValueError("R3 operations can appear in the map but can never be registered as tools")
        if self.status == "planned" and self.enabled:
            raise ValueError("a planned tool cannot be enabled")
        if self.risk_class is not RiskClass.R0 and not self.preview_template:
            raise ValueError("writes need a preview_template")
        if not self.required_rights:
            raise ValueError("required_rights must not be empty")
        return self


class Tool(Strict):
    model_view: ModelView
    code: CodeOnlyConfig

    @property
    def name(self) -> str:
        return self.model_view.name


class MapEntry(Strict):
    """One line of the whole-backend capability index."""
    op: str  # short name, e.g. orders.validate
    area: str  # section the entry belongs to
    method: str
    path: str
    summary: str
    needs: list[str]
    returns: str
    before: list[str]
    after: list[str]
    status: Literal["callable", "planned", "blocked"]
    tool: str | None = None  # registered tool that covers it
    reason: str | None = None  # why it is blocked


class ChainStep(Strict):
    tool: str
    takes: dict[str, str] = Field(default_factory=dict)  # argument -> "step_name.field" or "user"


class Chain(Strict):
    name: str
    when: str  # the kind of request this plan fits
    steps: list[ChainStep]
    confirm: str = ""   # which steps need the person's yes
    on_none: str = ""   # a step found nothing
    on_many: str = ""   # a step found several
    note: str = "Guidance for planning only. Each step still passes the policy gate and each write needs its own confirmation."
