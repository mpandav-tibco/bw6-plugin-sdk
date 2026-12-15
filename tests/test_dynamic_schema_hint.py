"""Dynamic-schema activities hint at the Input/Output Editor getters in the stub."""

import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import Activity, Descriptor, Field, Palette, Property
from palettekit.generator import render


def _descriptor(schema: str) -> Descriptor:
    return Descriptor(
        palette=Palette(
            name="DynTools",
            display_name="Dyn Tools",
            package="com.example.dyntools",
            namespace="http://ns.example.com/bw/palette/dyntools",
            version="1.0.0",
            provider="Example",
        ),
        activities=[Activity(
            name="RouteMessage",
            kind="sync",
            schema=schema,
            properties=[Property(name="mode", label="Mode", default="a")],
            input=[Field(name="text", type="string")],
            output=[Field(name="result", type="string")],
        )],
    )


def _stub_text(schema: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        out = render(_descriptor(schema), Path(tmp) / "workspace")
        stub = next(out.rglob("RouteMessageSynchronousActivity.java"))
        return stub.read_text(encoding="utf-8")


class DynamicSchemaHintTest(unittest.TestCase):
    def test_dynamic_stub_mentions_element_qname_getters(self):
        text = _stub_text("dynamic")
        self.assertIn("activityConfig.getInputElementQName()", text)
        self.assertIn("activityConfig.getOutputElementQName()", text)
        self.assertIn("activityConfig.getMode()", text)

    def test_inline_stub_does_not_mention_element_qname_getters(self):
        text = _stub_text("inline")
        self.assertNotIn("getInputElementQName", text)
        self.assertNotIn("getOutputElementQName", text)
        self.assertIn("activityConfig.getMode()", text)


if __name__ == "__main__":
    unittest.main()
