import os
import unittest
from pathlib import Path
from unittest import mock

from palettekit.cli import build_parser
from palettekit.cliref import render

DOCS_CLI = Path(__file__).resolve().parents[1] / "docs" / "CLI.md"
# The committed reference was rendered at this width; argparse wraps the
# usage lines from COLUMNS, so pin it instead of the terminal's size.
RENDER_WIDTH = "80"


class CliReferenceTest(unittest.TestCase):
    def test_reference_covers_every_command(self):
        parser = build_parser()
        markdown = render(parser)
        self.assertIn("# PaletteKit CLI reference", markdown)
        for command in ("generate", "plan", "build", "install", "engine", "dev",
                        "uninstall", "init", "doctor", "clean", "reference"):
            self.assertIn(f"`palettekit {command}`", markdown)
        self.assertIn("--bw-home", markdown)
        self.assertIn("--osgi-command", markdown)

    def test_docs_cli_md_matches_the_renderer(self):
        with mock.patch.dict(os.environ, {"COLUMNS": RENDER_WIDTH}):
            expected = render(build_parser())
        # argparse's usage wrapping differs between Python patch releases, so
        # compare with whitespace collapsed: drift in content still fails.
        self.assertEqual(
            " ".join(DOCS_CLI.read_text(encoding="utf-8").split()),
            " ".join(expected.split()),
            f"docs/CLI.md is stale; regenerate it from the renderer with COLUMNS={RENDER_WIDTH}")


if __name__ == "__main__":
    unittest.main()
