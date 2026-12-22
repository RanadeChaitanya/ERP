"""Every enabled tool has code behind it."""

from pathlib import Path

from dolibarr_mcp.handlers.office import HANDLERS as OFFICE
from dolibarr_mcp.handlers.sales import HANDLERS as SALES
from dolibarr_mcp.handlers.writes import HANDLERS
from dolibarr_mcp.registry.registry import load_registry

REG = load_registry()
LIVE = Path(__file__).resolve().parents[1] / "live_writes"
WRITES = [t for t in REG.list() if t.code.risk_class.value != "R0"]


def test_every_enabled_write_tool_has_a_live_write_test():
    missing = [t.name for t in WRITES if t.code.enabled and not (LIVE / f"test_{t.name}.py").exists()]
    assert not missing, missing


def test_every_write_tool_has_a_handler_and_is_enabled():
    assert {t.name for t in WRITES} == set(HANDLERS) | set(SALES) | set(OFFICE)
    assert [t.name for t in WRITES if not t.code.enabled] == []
