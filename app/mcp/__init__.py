"""The voice layer's tools offered to any MCP client (Claude Code, Claude Desktop, others). Run: python -m app.mcp

Files: server.py (the MCP protocol), service.py (what the tools do), approval.py (the Confirm page), setup.py
(one-time key setup). How it is used: docs/mcp.md. How it is packaged: scripts/export_mcp.py."""

# The one place the release names and number are written; the export script puts them into every release file.
PACKAGE = "dolibarr-mcp"  # MCPB manifest name and the name the server reports to clients
REGISTRY_NAME = "io.github.RanadeChaitanya/dolibarr-mcp"  # reverse-DNS name, as the MCP Registry requires
__version__ = "0.1.0"  # semantic version; raise it for every release
