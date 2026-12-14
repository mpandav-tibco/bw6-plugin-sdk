import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load


def _descriptor(runtime_template: str | None, directory: Path) -> Path:
    line = f"    runtimeTemplate: {runtime_template}\n" if runtime_template is not None else ""
    path = directory / "palette.yaml"
    path.write_text(
        "palette:\n  name: Demo\n  package: com.acme.bw\n  version: 1.0.0\n"
        "activities:\n  - name: Run\n    kind: sync\n" + line
        + "    input:\n      - { name: a, type: string }\n")
    return path


class RuntimeTemplateValidationTest(unittest.TestCase):
    def test_builtin_variants_and_unset_are_accepted(self):
        for value in (None, "sync", "async", "starter"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as td:
                load(_descriptor(value, Path(td)))

    def test_existing_directory_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            template = Path(td) / "mytemplate"
            template.mkdir()
            load(_descriptor(template.as_posix(), Path(td)))

    def test_unknown_value_is_rejected_with_a_clear_message(self):
        for value in ("graphql-query", "typo"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as td:
                with self.assertRaises(ValueError) as ctx:
                    load(_descriptor(value, Path(td)))
                message = str(ctx.exception)
                self.assertIn("runtimeTemplate", message)
                self.assertIn(value, message)
                self.assertIn("sync, async, starter", message)


if __name__ == "__main__":
    unittest.main()
