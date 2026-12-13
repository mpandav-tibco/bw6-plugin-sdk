import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load


class SRPacksTest(unittest.TestCase):
    def test_packs_load_as_shared_resource_refs(self):
        root = Path(__file__).resolve().parents[1]
        packs = sorted((root / "examples" / "sr-packs" / "sharedresources").glob("*.yaml"))
        self.assertGreaterEqual(len(packs), 5)
        for pack in packs:
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "palette.yaml"
                rel = pack.relative_to(root)
                p.write_text(
                    "schemaVersion: 1\n"
                    "palette: {name: PackTest, package: com.acme.pack}\n"
                    f"sharedResources:\n  - ref: {pack}\n"
                    "activities:\n  - name: A\n    output:\n      - {name: ok, type: string}\n"
                )
                d = load(p)
                self.assertEqual(len(d.shared_resources), 1)
                self.assertTrue(d.shared_resources[0].name)


if __name__ == "__main__":
    unittest.main()
