import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sharedresource_generator import generate_shared_resources

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "graphql-connector" / "palette.yaml"


class SharedResourcePatternTest(unittest.TestCase):
    """Locks in the native UI patterns we had to discover manually."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name) / "ws"
        descriptor = load(EXAMPLE)
        render(descriptor, out)
        generate_shared_resources(descriptor, out)
        cls.out = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str) -> str:
        path = next(self.out.glob(f"**/sections/{name}.java"))
        return path.read_text()

    def test_string_fields_use_native_binding_text(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertIn("BWSRFieldFactory.createAttributeBindingText", text)
        self.assertIn("getBindingManager().bind(basePathBindingField", text)

    def test_hidden_transport_fields_are_not_rendered(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertNotIn("hostBindingField", text)
        self.assertNotIn("portBindingField", text)

    def test_boolean_fields_use_native_check_button(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertIn("BWSRFieldFactory.createAttributeBindingCheckButton", text)
        self.assertIn("useWebSocketBindingField", text)

    def test_resource_fields_use_native_viewers(self):
        ssl = self.section("GraphQLClientSSLTLSSection")
        self.assertIn("BWResourceReferenceViewer", ssl)
        self.assertIn("bindBWNamedResourceReference", ssl)
        self.assertNotIn("createPropertyField", ssl)
        auth = self.section("GraphQLClientAuthenticationSection")
        self.assertIn("IdentityReferenceViewer", auth)
        self.assertIn("bindIndentityReference", auth)

    def test_every_binding_field_has_layout_data(self):
        for path in self.out.glob("**/*.java"):
            lines = path.read_text().splitlines()
            for i, line in enumerate(lines):
                if "BindingField = " not in line or "createSRAttributeBindingField" not in line:
                    continue
                following = "\n".join(lines[i + 1:i + 3])
                self.assertIn(".setLayoutData", following, f"{path}: {line.strip()}")


if __name__ == "__main__":
    unittest.main()
