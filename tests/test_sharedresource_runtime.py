"""Generated shared-resource runtime: shared state, password decryption, reserved names."""

import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sharedresource_generator import generate_shared_resources

DESCRIPTOR = """palette:
  name: Conn
  displayName: Conn
  package: com.example.conn
  namespace: http://ns.example.com/bw/palette/conn
  version: 1.0.0
  provider: Example

sharedResources:
  - name: Link
    displayName: Link
    fields:
      - { name: host, type: string, label: Host, default: "localhost" }
      - { name: secret, type: password, label: Secret, optional: true }
%s
activities:
  - name: Call
    kind: sync
    schema: inline
    resource: Link
    description: Calls out.
    properties:
      - { name: link, label: Link, moduleProperty: true }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""


def generate(root: Path, extra: str = "") -> Path:
    (root / "palette.yaml").write_text(DESCRIPTOR % extra, encoding="utf8")
    descriptor = load(root / "palette.yaml")
    out = root / "ws"
    render(descriptor, out)
    generate_shared_resources(descriptor, out)
    return out


class SharedResourceRuntimeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = generate(Path(tmp.name))
        cls.interface = next(cls.out.glob("**/runtime/LinkResource.java")).read_text()
        cls.impl = next(cls.out.glob("**/runtime/LinkResourceImpl.java")).read_text()

    def test_resource_exposes_state_shared_by_all_activities(self):
        # every activity has its own runtime bundle, so statics are per activity; the resource is the one shared object
        self.assertIn("ConcurrentMap<String, Object> getSharedState()", self.interface)
        self.assertIn("ConcurrentHashMap", self.impl)
        self.assertIn("getSharedState()", self.impl)

    def test_passwords_are_decrypted(self):
        # Studio stores passwords obfuscated (#!...); the runtime must not hand ciphertext to the connector
        self.assertIn("getDecryptedPasswordValue", self.impl)

    def test_plain_fields_are_not_decrypted(self):
        self.assertEqual(self.impl.count("getDecryptedPasswordValue"), 1)

    def test_reserved_field_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError) as caught:
            generate(Path(td), "      - { name: sharedState, type: string, label: State }\n")
        self.assertIn("sharedState", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
