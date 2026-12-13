import unittest
import xml.etree.ElementTree as ET

from palettekit.descriptor import Field
from palettekit.schema import generate_activity_xsd

XS = "{http://www.w3.org/2001/XMLSchema}"


class SchemaTest(unittest.TestCase):
    def test_nested_repeating_enum_and_optional(self):
        xsd = generate_activity_xsd(
            "PriceOrder",
            "http://ns.acme.com/bw/palette/demotools",
            input_fields=[
                Field(name="orderId", type="string"),
                Field(
                    name="customer",
                    type="object",
                    fields=[
                        Field(name="segment", type="string", enum=["GOLD", "SILVER"]),
                    ],
                ),
                Field(
                    name="items",
                    type="array",
                    item_name="item",
                    fields=[
                        Field(name="quantity", type="int"),
                        Field(name="unitPrice", type="decimal"),
                    ],
                ),
                Field(name="discountCode", type="string", optional=True),
            ],
            output_fields=[Field(name="total", type="decimal")],
            fault_fields=[Field(name="errorMsg", type="string", optional=True)],
        )

        root = ET.fromstring(xsd)
        self.assertEqual(root.get("targetNamespace"), "http://ns.acme.com/bw/palette/demotools/PriceOrder")
        names = {e.get("name") for e in root.iter(f"{XS}element")}
        self.assertIn("PriceOrderInput", names)
        self.assertIn("PriceOrderOutput", names)
        self.assertIn("PriceOrderFault", names)
        self.assertIn("item", names)
        self.assertIn("quantity", names)

        # repeating item element
        item = next(e for e in root.iter(f"{XS}element") if e.get("name") == "item")
        self.assertEqual(item.get("maxOccurs"), "unbounded")

        # optional elements
        discount = next(e for e in root.iter(f"{XS}element") if e.get("name") == "discountCode")
        self.assertEqual(discount.get("minOccurs"), "0")

        # enum
        values = {e.get("value") for e in root.iter(f"{XS}enumeration")}
        self.assertEqual(values, {"GOLD", "SILVER"})

    def test_no_duplicate_global_elements(self):
        xsd = generate_activity_xsd(
            "A", "http://ns", [Field(name="x")], [Field(name="x")], [Field(name="x")]
        )
        root = ET.fromstring(xsd)
        globals_ = [e.get("name") for e in root if e.tag == f"{XS}element"]
        self.assertEqual(len(globals_), len(set(globals_)))


if __name__ == "__main__":
    unittest.main()
