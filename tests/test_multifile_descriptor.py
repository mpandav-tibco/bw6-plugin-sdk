import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load

ROOT = Path(__file__).resolve().parent.parent


class MultiFileDescriptorTest(unittest.TestCase):
    def test_example_descriptor(self):
        d = load(ROOT / "examples" / "multifile-descriptor" / "palette.yaml")
        self.assertEqual([a.name for a in d.activities], ["CallApi", "PollEvents"])
        self.assertEqual([r.name for r in d.shared_resources], ["HTTPConnection", "OAuth2Client"])
        self.assertEqual(d.activities[1].kind, "starter")
        self.assertEqual(d.activities[1].resource, "OAuth2Client")

    def test_main_manifest_refs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "activities").mkdir()
            (root / "sharedresources").mkdir()
            (root / "sharedresources" / "conn.yaml").write_text(
                "name: Conn\ndisplayName: Conn\nfields:\n  - {name: endpoint, type: string}\n"
            )
            (root / "activities" / "a.yaml").write_text(
                "name: DoThing\nkind: sync\nresource: Conn\nproperties:\n  - {name: conn, label: Conn, type: resourceRef, resource: Conn}\noutput:\n  - {name: ok, type: string}\n"
            )
            (root / "palette.yaml").write_text(
                "schemaVersion: 1\n"
                "palette: {name: X, package: com.acme.x}\n"
                "sharedResources:\n  - ref: ./sharedresources/conn.yaml\n"
                "activities:\n  - ref: ./activities/a.yaml\n"
            )
            d = load(root / "palette.yaml")
            self.assertEqual(d.palette.name, "X")
            self.assertEqual(d.shared_resources[0].name, "Conn")
            self.assertEqual(d.activities[0].name, "DoThing")
            self.assertEqual(d.activities[0].resource, "Conn")

    def test_inline_and_ref_mix(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.yaml").write_text("name: A\noutput:\n  - {name: ok, type: string}\n")
            (root / "palette.yaml").write_text(
                "palette: {name: X, package: com.acme.x}\n"
                "activities:\n  - ref: ./a.yaml\n  - name: B\n    output:\n      - {name: ok, type: string}\n"
            )
            d = load(root / "palette.yaml")
            self.assertEqual([a.name for a in d.activities], ["A", "B"])


if __name__ == "__main__":
    unittest.main()
