import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load


class DescriptorP1Test(unittest.TestCase):
    def test_schema_version_supported(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""schemaVersion: 1
palette: {name: X, package: com.acme.x}
activities: [{name: A, output: [{name: ok, type: string}]}]
""")
            d = load(p)
            self.assertEqual(d.palette.name, "X")

    def test_unknown_schema_version_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""schemaVersion: 99
palette: {name: X, package: com.acme.x}
activities: [{name: A, output: [{name: ok, type: string}]}]
""")
            with self.assertRaises(ValueError):
                load(p)

    def test_property_resource_ref_typed(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""palette: {name: X, package: com.acme.x}
sharedResources:
  - name: Conn
    displayName: Conn
    fields: [{name: endpoint, type: string}]
activities:
  - name: A
    resource: Conn
    properties:
      - {name: conn, label: Conn, type: resourceRef, resource: Conn}
    output: [{name: ok, type: string}]
""")
            d = load(p)
            self.assertEqual(d.activities[0].properties[0].resource, "Conn")


if __name__ == "__main__":
    unittest.main()
