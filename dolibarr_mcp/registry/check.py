"""python -m dolibarr_mcp.registry.check : run the tests, compare the committed index with the live API, print a one-page summary.
Exit code 1 if a test fails or the Dolibarr API changed. Live write tests only run when the test instance (port 8081) is up."""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
import warnings
from collections import Counter

from .. import config
from .map import generate
from .registry import load_registry
from .tokens import count_tokens


def live_spec() -> dict:
    import os
    import re
    from pathlib import Path
    key = os.environ.get("DOLAPIKEY") or re.search(r"api_key\s*=\s*(\S+)", Path("D:/ERP/secrets/dolibarr-admin.txt").read_text()).group(1)
    req = urllib.request.Request(f"{generate.BASE}/explorer/swagger.json", headers={"DOLAPIKEY": key})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def diff(old: list[dict], new: list[dict]) -> list[str]:
    a = {f"{e['method']} {e['path']}": e for e in old}
    b = {f"{e['method']} {e['path']}": e for e in new}
    out = [f"REMOVED from Dolibarr: {k}" for k in sorted(set(a) - set(b))] + [f"NEW in Dolibarr: {k}" for k in sorted(set(b) - set(a))]
    for k in sorted(set(a) & set(b)):
        for f in ("needs", "returns", "status", "tool"):
            if a[k][f] != b[k][f]:
                out.append(f"CHANGED {k} {f}: {a[k][f]} -> {b[k][f]}")
    return out


def main() -> int:
    warnings.simplefilter("ignore")
    tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "-W", "ignore"], capture_output=True, text=True)
    print("TESTS:", tests.stdout.strip().splitlines()[-1] if tests.stdout.strip() else tests.stderr[-300:])
    if tests.returncode:
        print("\n".join(l for l in tests.stdout.splitlines() if l.startswith(("FAILED", "ERROR"))))

    committed = json.loads((generate.OUT / "capability_index.json").read_text(encoding="utf-8"))
    try:
        changes = diff(committed, [e.model_dump() for e in generate.build_entries(live_spec())])
        print("API vs committed index:", f"{len(changes)} DIFFERENCE(S)" if changes else "identical")
        print("\n".join("  " + c for c in changes[:40]))
    except OSError as e:
        changes = [str(e)]
        print(f"API vs committed index: NOT CHECKED, Dolibarr not reachable ({e})")

    reg = load_registry()
    print("\nTOOLS      enabled disabled")
    for risk in ("R0", "R1", "R2"):
        ts = [t for t in reg.list() if t.code.risk_class.value == risk]
        print(f"  {risk}       {sum(t.code.enabled for t in ts):7} {sum(not t.code.enabled for t in ts):8}")
    print("OPERATIONS", dict(Counter(e["status"] for e in committed)))
    sizes = json.loads((generate.OUT / "sizes.json").read_text())
    biggest = sorted((v["tokens_est"] for v in sizes["sections"].values()), reverse=True)[: config.PICKER_MAX_SECTIONS]
    from .export import chains_text
    total = sizes["overview"]["tokens_est"] + count_tokens(chains_text()).tokens + sum(biggest)
    print(f"TOKENS      overview + {config.PICKER_MAX_SECTIONS} largest sections + chains = {total} of budget {config.INDEX_BUDGET_TOKENS}"
          f" ({sizes['method']}{'' if sizes['exact'] else ', ESTIMATE'})")
    print("DISABLED")
    for t in reg.list():
        if not t.code.enabled:
            print(f"  {t.name}: {t.code.disabled_reason or 'no reason recorded'}")
    return 1 if tests.returncode or changes else 0


if __name__ == "__main__":
    sys.exit(main())
