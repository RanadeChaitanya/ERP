"""Every known multi-step sequence uses tools that exist."""

import pytest

from dolibarr_mcp.registry.map.chains import CHAINS
from dolibarr_mcp.registry.map.classify import blocked_reason
from dolibarr_mcp.registry.registry import load_registry

REG = load_registry()
NAMES = {t.name for t in REG.list()}


@pytest.mark.parametrize("chain", CHAINS, ids=lambda c: c.name)
def test_chain_tools_exist_are_allowed_and_data_flows_forward(chain):
    seen = set()
    for step in chain.steps:
        assert step.tool in NAMES, step.tool
        t = REG.get(step.tool)
        assert t.code.risk_class.value in ("R0", "R1", "R2")
        assert blocked_reason(t.code.dolibarr_endpoint.method, t.code.dolibarr_endpoint.path) is None
        props = t.model_view.arguments["properties"]
        for arg, source in step.takes.items():
            assert arg in props, (step.tool, arg)
            assert source == "user" or source.split(".")[0] in seen, (step.tool, source)
        seen.add(step.tool)


@pytest.mark.parametrize("chain", CHAINS, ids=lambda c: c.name)
def test_chain_says_what_needs_confirmation_and_what_to_do_on_none_or_many(chain):
    assert chain.confirm and chain.on_none and chain.on_many
    writes = [s.tool for s in chain.steps if REG.get(s.tool).code.risk_class.value != "R0"]
    assert (chain.confirm == "none") == (not writes), writes
