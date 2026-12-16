"""Event-source validators must match BW's own palette wiring.

BW's ``ReceiveEventValidator`` loads ``<Activity>Validator`` from the model
bundle and casts it to ``com.tibco.bw.validation.process.EventSourceConfigurationValidator``;
a plain activity validator is cast to ``ActivityConfigurationValidator``
instead (see BW's file palette: ``FilePollerValidator`` vs
``ReadFileValidator``).  The model bundle reaches that API through the same
``Import-Package`` entry as BW's own palettes - there is no ``Require-Bundle``
on the validation bundle.
"""

import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render

ROOT = Path(__file__).resolve().parent.parent

VALIDATION_IMPORT = 'com.tibco.bw.validation.process;version="[6.0.0,7.0.0)"'


def _unfold(text: str) -> str:
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith(" ") and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return "\n".join(lines)


def _header(manifest: str, name: str) -> str | None:
    for line in _unfold(manifest).split("\n"):
        if line.lower().startswith(name.lower() + ":"):
            return line.split(":", 1)[1].strip()
    return None


def _entries(value: str | None) -> list[str]:
    if not value:
        return []
    out, current, quoted = [], "", False
    for ch in value:
        if ch == '"':
            quoted = not quoted
        if ch == "," and not quoted:
            out.append(current.strip())
            current = ""
        else:
            current += ch
    if current.strip():
        out.append(current.strip())
    return out


def _bundle_of(path: Path, out: Path) -> Path:
    for parent in (path, *path.parents):
        if (parent / "META-INF" / "MANIFEST.MF").is_file():
            return parent
        if parent == out:
            break
    raise AssertionError(f"no bundle manifest above {path}")


class _Rendered(unittest.TestCase):
    EXAMPLES = ("starter-only", "signalin-activity", "demo-tools", "async-activity")

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.outputs = {}
        for name in cls.EXAMPLES:
            descriptor = load(ROOT / "examples" / name / "palette.yaml")
            cls.outputs[name] = render(descriptor, Path(cls._tmp.name) / name)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def validator(self, example: str, activity: str) -> Path:
        out = self.outputs[example]
        matches = sorted(out.rglob(f"{activity}Validator.java"))
        self.assertEqual(len(matches), 1, f"{activity}Validator.java in {example}")
        return matches[0]

    def manifest(self, example: str, activity: str) -> str:
        out = self.outputs[example]
        validator = self.validator(example, activity)
        bundle = _bundle_of(validator, out)
        return (bundle / "META-INF" / "MANIFEST.MF").read_text()


class EventSourceValidatorTest(_Rendered):
    def test_starter_and_signalin_wire_validation_api_like_bw(self):
        for example, activity in (("starter-only", "WatchEvents"),
                                  ("signalin-activity", "SignalReceived")):
            with self.subTest(example=example):
                manifest = self.manifest(example, activity)
                imports = _entries(_header(manifest, "Import-Package"))
                self.assertEqual(
                    [entry for entry in imports
                     if entry.startswith("com.tibco.bw.validation.process;")],
                    [VALIDATION_IMPORT])
                # BW's palettes use Import-Package, not Require-Bundle.
                self.assertIsNone(_header(manifest, "Require-Bundle"))
                self.assertIsNone(_header(manifest, "DynamicImport-Package"))

    def test_starter_and_signalin_validators_are_event_source_validators(self):
        for example, activity in (("starter-only", "WatchEvents"),
                                  ("signalin-activity", "SignalReceived")):
            with self.subTest(example=example):
                text = self.validator(example, activity).read_text()
                self.assertIn(
                    "implements EventSourceConfigurationValidator", text)
                self.assertIn(
                    "public void validateBWEventSourceConfiguration("
                    "EventSourceValidationContext context)", text)
                self.assertIn("context.getEventSourceConfigurationModel()", text)
                self.assertNotIn("ActivityConfigurationValidator", text)
                self.assertNotIn("validateBWActivityConfiguration", text)
                self.assertNotIn("getActivityConfigurationModel(", text)

    def test_sync_and_async_activity_validators_are_unchanged(self):
        for example, activity in (("demo-tools", "PriceOrder"),
                                  ("async-activity", "SubmitJob")):
            with self.subTest(example=example):
                manifest = self.manifest(example, activity)
                imports = _entries(_header(manifest, "Import-Package"))
                self.assertIn(VALIDATION_IMPORT, imports)
                self.assertIsNone(_header(manifest, "Require-Bundle"))
                text = self.validator(example, activity).read_text()
                self.assertIn(
                    "implements ActivityConfigurationValidator", text)
                self.assertIn(
                    "public void validateBWActivityConfiguration("
                    "ActivityValidationContext context)", text)
                self.assertIn("context.getActivityConfigurationModel()", text)
                self.assertNotIn("EventSourceConfigurationValidator", text)
                self.assertNotIn("validateBWEventSourceConfiguration", text)


if __name__ == "__main__":
    unittest.main()
