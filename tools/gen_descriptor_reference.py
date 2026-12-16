#!/usr/bin/env python3
"""Regenerate (or check) docs/DESCRIPTOR-REFERENCE.md from the JSON Schema.

Usage:
    python tools/gen_descriptor_reference.py           # rewrite the reference
    python tools/gen_descriptor_reference.py --check   # fail if it is stale

The reference is rendered by palettekit/docgen_reference.py from
palettekit/descriptor_schema.py; this script only owns the file path so it
can be run without installing the package.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from palettekit.docgen_reference import render_descriptor_reference  # noqa: E402

TARGET = Path(__file__).resolve().parent.parent / "docs" / "DESCRIPTOR-REFERENCE.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="exit 1 (without writing) when the committed file differs")
    args = parser.parse_args(argv)
    expected = render_descriptor_reference()
    if args.check:
        actual = TARGET.read_text(encoding="utf-8") if TARGET.is_file() else None
        if actual != expected:
            print(f"{TARGET} is out of date; regenerate with: "
                  "python tools/gen_descriptor_reference.py", file=sys.stderr)
            return 1
        print(f"{TARGET} is up to date")
        return 0
    TARGET.write_text(expected, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
