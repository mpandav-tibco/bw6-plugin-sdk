import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sharedresource_generator import generate_shared_resources


class MultiSharedResourceTest(unittest.TestCase):
    def test_multiple_shared_resources_generate_projects(self):
        d = Path(tempfile.mkdtemp())
        (d / "palette.yaml").write_text("""
palette:
  name: Demo
  package: com.example.demo
  namespace: http://example.com/demo
  version: 1.0.0
  pluginId: com.example.demo.palette.demo
sharedResources:
  - name: ClientConn
    displayName: Client Connection
    fields:
      - { name: host, type: string }
  - name: ListenerConn
    displayName: Listener Connection
    fields:
      - { name: port, type: int }
activities:
  - name: Send
    kind: sync
    resource: ClientConn
    input: [{name: value, type: string}]
    output: [{name: ok, type: boolean}]
  - name: Receive
    kind: starter
    resource: ListenerConn
    output: [{name: value, type: string}]
""")
        desc = load(d / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            render(desc, out)
            projs = generate_shared_resources(desc, out)
            names = {p.name for p in projs}
            self.assertIn("com.example.demo.sharedresource.clientconn.model", names)
            self.assertIn("com.example.demo.sharedresource.listenerconn.model", names)
            self.assertTrue((out / "com.example.demo.sharedresource.clientconn.model").exists())
            self.assertTrue((out / "com.example.demo.sharedresource.listenerconn.runtime").exists())

    def test_invalid_resource_ref_still_fails(self):
        d = Path(tempfile.mkdtemp())
        (d / "palette.yaml").write_text("""
palette:
  name: Demo
  package: com.example.demo
  namespace: http://example.com/demo
  version: 1.0.0
  pluginId: com.example.demo.palette.demo
sharedResources:
  - name: ClientConn
    fields:
      - { name: host, type: string }
activities:
  - name: Send
    kind: sync
    resource: Missing
    input: [{name: value, type: string}]
    output: [{name: ok, type: boolean}]
""")
        with self.assertRaises(Exception):
            load(d / "palette.yaml")


if __name__ == "__main__":
    unittest.main()
