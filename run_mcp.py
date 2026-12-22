"""Starts the MCP server from any folder: an MCP client runs `python <full path>/run_mcp.py`."""

import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
runpy.run_module("dolibarr_mcp", run_name="__main__", alter_sys=True)
