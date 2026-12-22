"""Dolibarr MCP: lets any AI app that speaks the Model Context Protocol (Claude Code, Claude Desktop, others) work in Dolibarr ERP
through the person's own API key. Run: python -m dolibarr_mcp   (first time: python -m dolibarr_mcp setup)

Files: server.py (the MCP protocol), service.py (what the tools do), approval.py (the Confirm and preview pages), setup.py (one-time key setup),
registry/ (the tool definitions), policy/ (who may do what, and when to ask), handlers/ (what each tool does in Dolibarr), undo/, audit/.
How it is used: docs/mcp.md. How it is packaged: scripts/export_mcp.py."""


# The one place the release names and number are written; the export script puts them into every release file.
PACKAGE = "dolibarr-mcp"  # MCPB manifest name and the name the server reports to clients
REGISTRY_NAME = "io.github.RanadeChaitanya/dolibarr-mcp"  # reverse-DNS name, as the MCP Registry requires
__version__ = "0.1.0"  # semantic version; raise it for every release
