"""Packs the MCP server into dist/dolibarr-mcp.zip, ready to copy to another computer.

Only the listed folders and files go in, so no key, .env, database or log can slip into the package."""

from __future__ import annotations

import sys
import zipfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEEDS = ["pydantic", "pydantic-settings", "cryptography", "jsonschema", "httpx", "python-dotenv", "mcp"]  # what app.mcp imports
NAME = "dolibarr-mcp"

INSTALL_PS1 = """# Run in this folder:  powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 'Python 3.11 or newer is needed')"
if ($LASTEXITCODE) { exit 1 }
python -m venv .venv
.venv\\Scripts\\python -m pip install --quiet -r requirements.txt
if ($LASTEXITCODE) { exit 1 }
.venv\\Scripts\\python -m app.mcp setup
"""

INSTALL_SH = """#!/bin/sh
# Run in this folder:  sh install.sh
set -e
cd "$(dirname "$0")"
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 'Python 3.11 or newer is needed')"
python3 -m venv .venv
.venv/bin/python -m pip install --quiet -r requirements.txt
.venv/bin/python -m app.mcp setup
"""


def files() -> list[tuple[str, bytes]]:
    paths = [p for folder in ("app", "config") for p in sorted((ROOT / folder).rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    out = [(p.relative_to(ROOT).as_posix(), p.read_bytes()) for p in [*paths, ROOT / "run_mcp.py"]]
    out.append(("README.md", (ROOT / "docs" / "mcp.md").read_bytes()))
    out.append(("requirements.txt", "".join(f"{n}=={version(n)}\n" for n in NEEDS).encode()))
    out.append(("install.ps1", INSTALL_PS1.replace("\n", "\r\n").encode()))
    out.append(("install.sh", INSTALL_SH.encode()))
    return out


def main() -> None:
    target = ROOT / "dist" / f"{NAME}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files():
            z.writestr(f"{NAME}/{name}", data)
    print(f"{target} ({target.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    sys.exit(main())
