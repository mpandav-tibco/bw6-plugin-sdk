import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load


class DesignPrinciplesTest(unittest.TestCase):
    def test_multiple_shared_resources_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "p.yaml"
            p.write_text("""palette:
  name: X
  package: com.acme.x
sharedResources:
  - name: A
    displayName: A
    fields: [{name: u, type: string}]
  - name: B
    displayName: B
    fields: [{name: u, type: string}]
activities:
  - name: One
    resource: A
    output: [{name: ok, type: string}]
""")
            d = load(p)
            self.assertEqual([r.name for r in d.shared_resources], ["A", "B"])

    def test_module_property_flag_parsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "p.yaml"
            p.write_text("""palette:
  name: X
  package: com.acme.x
activities:
  - name: One
    properties:
      - { name: a, label: A, moduleProperty: true }
      - { name: b, label: B, moduleProperty: false, tab: advanced }
    output: [{name: ok, type: string}]
""")
            d = load(p)
            self.assertTrue(d.activities[0].properties[0].module_property)
            self.assertFalse(d.activities[0].properties[1].module_property)


if __name__ == "__main__":
    unittest.main()
