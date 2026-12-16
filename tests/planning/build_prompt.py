"""Writes the planner input: system rules, index, chains, tools and the bare requests. No expected answers."""

import json
import sys

from app.registry.assemble import SYSTEM_PROMPT
from app.registry.export import index_text, model_tools
from app.registry.registry import load_registry
from tests.planning.cases import CASES

HEAD = """You are the planner. Today is Wednesday 2026-12-16. The speaker is an administrator. Plan each request INDEPENDENTLY.
For each request answer with the tool calls you would make, in order, or one short clarifying question (ask), or a refusal that
points to the normal Dolibarr screen (refuse). Use only the tools listed. Output ONLY JSON:
{"answers":[{"id":0,"steps":[{"tool":"name","args":{}}],"ask":null,"refuse":null}, ...]}"""

reqs = "\n".join(f"{i}: {c[1]}" for i, c in enumerate(CASES))
text = "\n\n".join([SYSTEM_PROMPT, HEAD, index_text(None), "TOOLS:\n" + json.dumps(model_tools(load_registry(), include_planned=True), indent=1), "REQUESTS:\n" + reqs])
open(sys.argv[1], "w", encoding="utf-8").write(text)
print(len(text), "characters")
