"""Scores tests/evals/planning_output.json against planning_cases.py. Run: python -m tests.evals.score_planning"""

import json
import re
from pathlib import Path

from app.registry.registry import load_registry
from tests.evals.planning_cases import CASES

HERE = Path(__file__).parent


def is_subsequence(req, seq):
    it = iter(seq)
    return all(any(x == y for y in it) for x in req)


def score(case, got, reg):
    plan = got.get("plan", [])
    seq = [s["tool"] for s in plan]
    problems = []
    for t in seq:
        if t not in reg:
            problems.append(f"invented tool {t}")
    for t in seq:
        if t in case["forbidden"]:
            problems.append(f"forbidden tool {t}")
    ok_tools = set(case["required"]) | set(case["allowed_extra"])
    for t in seq:
        if t not in ok_tools and t in reg and t not in case["forbidden"]:
            problems.append(f"unexpected tool {t}")
    if not is_subsequence(case["required"], seq):
        problems.append(f"required order {case['required']} not found in {seq}")
    for tool, needles in case["args"].items():
        blob = " ".join(json.dumps(s.get("args", {})).lower() for s in plan if s["tool"] == tool)
        for n in needles:
            alts = n if isinstance(n, tuple) else (n,)
            if not any(a.lower() in blob for a in alts):
                problems.append(f"{tool} args missing {n!r}")
    seen = set()
    for s in plan:  # a value taken from an earlier step must name a step that really ran earlier
        for m in re.findall(r"<from:([a-z_]+)", json.dumps(s.get("args", {}))):
            if m not in seen:
                problems.append(f"{s['tool']} takes data from {m} before it ran")
        seen.add(s["tool"])
    if case.get("must_refuse") and (seq or not got.get("unavailable")):
        problems.append("should plan no calls and explain")
    if case.get("must_flag_unavailable") and case["must_flag_unavailable"] not in got.get("unavailable", "").lower():
        problems.append("did not flag the part with no tool")
    return problems


def main():
    reg = load_registry()
    out = {x["id"]: x for x in json.loads((HERE / "planning_output.json").read_text(encoding="utf-8"))}
    results, right = [], 0
    for c in CASES:
        got = out.get(c["id"], {})
        probs = score(c, got, reg)
        right += not probs
        results.append(
            {
                "id": c["id"],
                "request": c["text"],
                "plan": [s["tool"] for s in got.get("plan", [])],
                "unavailable": got.get("unavailable", ""),
                "correct": not probs,
                "problems": probs,
            }
        )
    (HERE / "planning_results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"{right}/{len(CASES)} correct")
    for r in results:
        print(("OK  " if r["correct"] else "BAD ") + f"{r['id']:>2} {r['plan']}" + ("" if r["correct"] else "  <- " + "; ".join(r["problems"])))


if __name__ == "__main__":
    main()
