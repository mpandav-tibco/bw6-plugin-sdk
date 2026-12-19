"""Run the PaletteKit MCP server with ``python -m palettekit.mcp_server``."""

import sys

from .entrypoint import main

if __name__ == "__main__":
    sys.exit(main())
