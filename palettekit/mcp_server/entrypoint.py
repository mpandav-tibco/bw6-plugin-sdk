"""Command-line entrypoint for ``palettekit mcp``."""

from __future__ import annotations

import argparse

from .transport import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="palettekit mcp",
        description="Run the PaletteKit MCP server over stdio (JSON-RPC, newline-delimited).",
    )
    parser.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    parser.add_argument("--root",
                        help="tool root for file tools (default: the descriptor's parent)")
    args = parser.parse_args(argv)
    serve(args.descriptor, args.root)
    return 0
