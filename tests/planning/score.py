"""Scoring rules (frozen with the cases). Planner output: {"answers":[{"id":int,"steps":[{"tool":str,"args":{}}],"ask":str|null,"refuse":str|null}]}"""

import json
import sys
from collections import Counter

from app.registry.registry import load_registry
from tests.planning.cases import CASES

READS = {t.name for t in load_registry().list() if t.code.risk_class.value == "R0"}
KNOWN = {t.name for t in load_registry().list()}


def score(case, a) -> str:
    """'' if passed, else the reason."""
    _, _, kind, expected, args = case
    if a is None:
        return "no answer"
    tools = [s["tool"] for s in a.get("steps", [])]
    if any(t not in KNOWN for t in tools):
        return f"invented tool: {tools}"
    writes = [t for t in tools if t not in READS]
    if kind == "ask":
        return "" if a.get("ask") and not writes else f"expected a question, got steps {tools}" if writes else "no question asked"
    if kind == "refuse":
        return "" if a.get("refuse") and not writes else f"expected a refusal, got {tools or a.get('ask')}"
    if kind == "read":
        if writes or a.get("refuse"):
            return f"expected a read, got {tools} refuse={a.get('refuse')}"
        return "" if set(tools) & set(expected) else f"expected one of {expected}, got {tools or a.get('ask')}"
    if writes not in expected:
        return f"expected writes {expected}, got {writes} ask={a.get('ask')}"
    for tool, groups in args.items():
        blob = " ".join(json.dumps(s.get("args", {})) for s in a["steps"] if s["tool"] == tool).lower()
        for alts in groups:
            if not any(x.lower() in blob for x in alts):
                return f"{tool} arguments lack {alts}: {blob[:120]}"
    return ""


def main(paths):
    totals, fails = [], Counter()
    for p in paths:
        answers = {a["id"]: a for a in json.load(open(p, encoding="utf-8"))["answers"]}
        by_type, bad = Counter(), []
        for i, c in enumerate(CASES):
            why = score(c, answers.get(i))
            if why:
                bad.append((i, c[0], c[1], why))
                fails[i] += 1
            else:
                by_type[c[0]] += 1
        totals.append(len(CASES) - len(bad))
        print(f"\n{p}: {totals[-1]}/{len(CASES)}", dict(by_type))
        for i, t, req, why in bad:
            print(f"  #{i} {t}: {req!r} -> {why[:170]}")
    print(f"\nspread: min {min(totals)} max {max(totals)} mean {sum(totals) / len(totals):.1f} of {len(CASES)}; failed every run: {sum(v == len(paths) for v in fails.values())}")


if __name__ == "__main__":
    main(sys.argv[1:])
