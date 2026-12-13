import unittest

from palettekit.cli import build_parser
from palettekit.cliref import render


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


if __name__ == "__main__":
    unittest.main()
