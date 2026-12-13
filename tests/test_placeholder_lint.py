"""Every generated file must be fully rendered - no @@PLACEHOLDER@@ may survive."""
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sdk_generator import generate as generate_sdk
from palettekit.sharedresource_generator import generate_shared_resources
from tests.test_compile_codegen import DESCRIPTOR

ROOT = Path(__file__).resolve().parent.parent

TEXT_SUFFIXES = {".java", ".xml", ".properties", ".txt", ".md", ".yaml", ".yml", ".json",
                 ".xsd", ".xslt", ".ecore", ".genmodel", ".MF", ".html", ".js", ".css", ".sh", ".ini"}


class PlaceholderLintTest(unittest.TestCase):
    def assert_clean(self, descriptor_path: Path) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            descriptor = load(descriptor_path)
            workspace = root / "workspace"
            if len(descriptor.activities) > 1:
                generate_sdk(descriptor, workspace, root / ".work" / "staging")
            else:
                render(descriptor, workspace)
            if descriptor.shared_resources:
                generate_shared_resources(descriptor, workspace)
            for path in workspace.rglob("*"):
                if path.is_file() and path.suffix in TEXT_SUFFIXES:
                    self.assertNotIn("@@", path.read_text(errors="ignore"), str(path))

    def test_examples_have_no_unrendered_placeholders(self):
        for path in sorted((ROOT / "examples").glob("*/palette.yaml")):
            with self.subTest(example=path.parent.name):
                self.assert_clean(path)

    def test_all_ui_keys_have_no_unrendered_placeholders(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(DESCRIPTOR, encoding="utf-8")
            self.assert_clean(path)


if __name__ == "__main__":
    unittest.main()
