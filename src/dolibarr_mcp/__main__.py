"""python -m dolibarr_mcp         serve over stdio (this is what the MCP client starts)
python -m dolibarr_mcp setup   store your own Dolibarr address and API key, then show how to add the server to your client"""

from __future__ import annotations

import sys


def main() -> None:
    """Entry point of the `dolibarr-mcp` command and of `python -m dolibarr_mcp`."""
    if sys.argv[1:] == ["setup"]:
        from .setup import setup

        setup()
    elif not sys.argv[1:]:
        from .server import serve

        serve()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
