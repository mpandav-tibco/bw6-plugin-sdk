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

    def test_factory_builds_its_own_dependency_handler(self):
        # create() runs before the runtime sets the context's dependency handler,
        # so the factory must construct a ResourceDependencyHandler itself.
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
activities:
  - name: Send
    kind: sync
    resource: ClientConn
    input: [{name: value, type: string}]
    output: [{name: ok, type: boolean}]
""")
        desc = load(d / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            render(desc, out)
            generate_shared_resources(desc, out)
            factory = (out / "com.example.demo.sharedresource.clientconn.runtime" / "src"
                       / "com" / "example" / "demo" / "sharedresource" / "clientconn"
                       / "runtime" / "ClientConnResourceFactory.java")
            self.assertTrue(factory.is_file(), factory)
            text = factory.read_text()
            self.assertIn("ResourceReferenceDescriptorBuilder", text)
            self.assertIn("new ResourceDependencyHandler(descriptor)", text)
            # SharedResourceContext.getDependencyHandler() exists in BW 6.12 but was removed
            # in 6.13, so generated code must not call it (it would not compile there).
            self.assertNotIn("getDependencyHandler", text)
            self.assertEqual(text.count("new ResourceDependencyHandler(descriptor)"), 1)
            self.assertIn("handler = this.buildHandler(context, resource);", text)
            self.assertIn("context.getSharedResourceInstance()", text)
            manifest = (out / "com.example.demo.sharedresource.clientconn.runtime"
                        / "META-INF" / "MANIFEST.MF").read_text().replace("\n ", "")
            self.assertIn("com.tibco.bw.sharedresource.runtime.builder", manifest)

    def test_config_props_provider_is_generated(self):
        # Without a SharedResourceConfigPropsProviderFactory the runtime only
        # receives .name/.type/.enabled instead of the configured attributes.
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
      - { name: host, type: string, default: localhost }
      - { name: port, type: int, default: "8080" }
activities:
  - name: Send
    kind: sync
    resource: ClientConn
    input: [{name: value, type: string}]
    output: [{name: ok, type: boolean}]
""")
        desc = load(d / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            render(desc, out)
            generate_shared_resources(desc, out)
            model = out / "com.example.demo.sharedresource.clientconn.model"
            component = (model / "OSGI-INF" / "clientconnConfigPropsProvider.xml").read_text()
            self.assertIn("SharedResourceConfigPropsProviderFactory", component)
            self.assertIn("sharedResourceType", component)
            self.assertIn("{http://example.com/demo/sharedresource/clientconn}ClientConn", component)
            self.assertIn("interfaceType", component)
            provider = (model / "src-custom" / "com" / "example" / "demo" / "sharedresource"
                        / "clientconn" / "config" / "ClientConnConfigPropsProvider.java").read_text()
            self.assertIn("extends DefaultSharedResourceConfigPropsProvider", provider)
            self.assertIn("getEAttributeFromPropertyId", provider)
            factory = (model / "src-custom" / "com" / "example" / "demo" / "sharedresource"
                       / "clientconn" / "config" / "ClientConnConfigPropsProviderFactory.java").read_text()
            self.assertIn("extends SharedResourceConfigPropsProviderFactoryImpl", factory)
            manifest = (model / "META-INF" / "MANIFEST.MF").read_text()
            self.assertIn("Service-Component: OSGI-INF/clientconnConfigPropsProvider.xml", manifest)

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
        with self.assertRaises(ValueError):
            load(d / "palette.yaml")


if __name__ == "__main__":
    unittest.main()
