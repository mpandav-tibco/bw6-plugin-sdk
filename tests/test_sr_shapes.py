import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.sharedresource_generator import generate_shared_resources


class SRShapesTest(unittest.TestCase):
    def test_object_flatten_password_enum_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""palette: {name: X, package: com.acme.x}
sharedResources:
  - name: Conn
    displayName: Conn
    fields:
      - {name: endpoint, type: string, default: "http://localhost"}
      - {name: token, type: password}
      - {name: mode, type: string, enum: [A, B], default: A}
      - name: auth
        type: object
        fields:
          - {name: username, type: string}
          - {name: enabled, type: boolean, default: "true"}
activities:
  - name: A
    output: [{name: ok, type: string}]
""")
            d = load(p)
            out = Path(td) / "ws"
            generate_shared_resources(d, out)
            model = (out / "com.acme.x.sharedresource.conn.model" / "model" / "conn.sharedresource.ecore").read_text()
            self.assertIn('name="endpoint"', model)
            self.assertIn('name="token"', model)
            self.assertIn('name="authUsername"', model)
            self.assertIn('name="authEnabled"', model)
            self.assertIn('defaultValueLiteral="http://localhost"', model)
            runtime = next((out / "com.acme.x.sharedresource.conn.runtime").rglob("ConnResourceImpl.java")).read_text()
            self.assertIn("getAuthUsername()", runtime)
            self.assertIn("getToken()", runtime)

    def test_scalar_array_and_deep_object_supported(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""palette: {name: X, package: com.acme.x}
sharedResources:
  - name: Conn
    displayName: Conn
    fields:
      - {name: tags, type: array, itemType: string, default: "a,b"}
      - name: tls
        type: object
        fields:
          - name: trust
            type: object
            fields:
              - {name: storePath, type: string}
              - {name: enabled, type: boolean, default: "true"}
activities:
  - name: A
    output: [{name: ok, type: string}]
""")
            d = load(p)
            out = Path(td) / "ws"
            generate_shared_resources(d, out)
            model = (out / "com.acme.x.sharedresource.conn.model" / "model" / "conn.sharedresource.ecore").read_text()
            self.assertIn('name="tags"', model)
            self.assertIn('name="tlsTrustStorePath"', model)
            self.assertIn('name="tlsTrustEnabled"', model)

    def test_array_of_objects_supported_as_containment(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "p.yaml"
            p.write_text("""palette: {name: X, package: com.acme.x}
sharedResources:
  - name: Conn
    displayName: Conn
    fields:
      - name: endpoints
        type: array
        fields:
          - {name: host, type: string}
          - {name: port, type: int}
activities:
  - name: A
    output: [{name: ok, type: string}]
""")
            d = load(p)
            out = Path(td) / "ws"
            generate_shared_resources(d, out)
            model = (out / "com.acme.x.sharedresource.conn.model" / "model" / "conn.sharedresource.ecore").read_text()
            self.assertIn('containment="true"', model)
            self.assertIn('name="endpoints"', model)
            self.assertIn('name="ConnEndpointsEntry"', model)
            self.assertIn('name="host"', model)
            self.assertIn('name="port"', model)


if __name__ == "__main__":
    unittest.main()
