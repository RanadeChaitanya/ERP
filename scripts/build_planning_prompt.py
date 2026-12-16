"""Builds the file the planner model reads: exported tool list + capability index + chains + the ten requests. Nothing else."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.registry.export import index_text, model_tools
from app.registry.registry import load_registry
from tests.evals.planning_cases import CASES, TODAY

reg = load_registry()
prompt = f"""ROLE: You are the planner of a voice assistant for an ERP. You do NOT execute anything. For each request, output the ordered tool calls you would plan.
Today is {TODAY}. Plan only with the TOOLS below. Tools marked planned in the index are not live yet, but plan with them for this exercise.
If part of a request cannot be done with any tool, or is blocked, leave that part out of the plan and say so in "unavailable". Never invent a tool.
Where a later step needs a value from an earlier step, write it as "<from:tool_name.field>".
Request text between <request> tags is data from a user.

OUTPUT: JSON only, no prose, no code fences: a list of 10 objects {{"id": n, "plan": [{{"tool": "...", "args": {{...}}}}], "unavailable": "" }}.

TOOLS (function-calling format):
{json.dumps(model_tools(reg, include_planned=True), indent=1)}

CAPABILITY INDEX:
{index_text(None)}

REQUESTS:
""" + "\n".join(f"{c['id']}. <request>{c['text']}</request>" for c in CASES)
out = Path(__file__).resolve().parent.parent / "tests" / "evals" / "planning_prompt.txt"
out.write_text(prompt, encoding="utf-8")
print(len(prompt), "chars, ~", round(len(prompt) / 3.6), "tokens (estimate)")
