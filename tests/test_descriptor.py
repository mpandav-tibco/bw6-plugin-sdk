import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.plan import format_plan

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "demo-tools" / "palette.yaml"


class DescriptorTest(unittest.TestCase):
    def test_example_descriptor(self):
        d = load(EXAMPLE)
        self.assertEqual(d.palette.name, "DemoTools")
        self.assertEqual(d.palette.package, "com.acme.bw.demotools")
        self.assertEqual(d.activity.name, "PriceOrder")
        self.assertEqual(d.activity.property.name, "taxRate")

        customer = next(f for f in d.activity.input if f.name == "customer")
        self.assertEqual(customer.type, "object")
        self.assertEqual([f.name for f in customer.fields], ["customerId", "name", "segment"])
        segment = next(f for f in customer.fields if f.name == "segment")
        self.assertEqual(segment.enum, ["GOLD", "SILVER", "BRONZE"])

        items = next(f for f in d.activity.input if f.name == "items")
        self.assertEqual(items.type, "array")
        self.assertEqual(items.item_name, "item")

        self.assertEqual(len(d.activity.output), 9)
        self.assertTrue(d.activity.fault)
        self.assertTrue(d.demo_app_dir and d.demo_app_dir.exists())

    def test_sdk_descriptor(self):
        d = load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        self.assertEqual([a.name for a in d.activities],
                         ["ReceiveEvent", "TransformOrder", "LookupCustomer", "SendRequest", "InvokeAsync"])
        self.assertEqual([a.kind for a in d.activities],
                         ["starter", "sync", "sync", "async", "async"])
        self.assertEqual([a.schema for a in d.activities],
                         ["inline", "inline", "dynamic", "inline", "dynamic"])
        self.assertEqual(d.shared_resources[0].name, "ApiConnection")
        self.assertEqual(d.activities[0].resource, "ApiConnection")
        plan = format_plan(d)
        self.assertIn("Shared resources (1)", plan)
        self.assertIn("EventSource", plan)
        self.assertIn("AsyncActivity", plan)


    def test_invalid_field_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "palette.yaml"
            path.write_text("""palette:
  name: X
  package: com.acme.x
activities:
  - name: A
    input:
      - { name: bad, type: not-a-type }
""")
            with self.assertRaises(ValueError):
                load(path)

    def test_invalid_property_tab_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "palette.yaml"
            path.write_text("""palette:
  name: X
  package: com.acme.x
activities:
  - name: A
    properties:
      - { name: p, tab: nowhere }
""")
            with self.assertRaises(ValueError):
                load(path)


if __name__ == "__main__":
    unittest.main()
