"""Generated shared-resource runtime: shared state, password decryption, reserved names."""

import os
import shutil
import subprocess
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


IDENTITY_QNAME = "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject}SubjectConfiguration"

REFERENCE_DESCRIPTOR = DESCRIPTOR.replace("%s\n", """      - name: sslClient
        type: string
        label: SSL Client
        optional: true
        resourceType: "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration"
        resourceFileExtension: sslClientResource
      - name: identity
        type: string
        label: Identity
        resourceType: "%s"
        resourceFileExtension: sipResource
        resourceViewer: identity
""".replace("%s", IDENTITY_QNAME))

IDENTITY_EXTRA = """      - name: identity
        type: string
        label: Identity Provider
        optional: true
        resourceType: "%s"
        resourceFileExtension: sipResource
        resourceViewer: identity
""".replace("%s", IDENTITY_QNAME)


def _bw_jars() -> list[str]:
    home = os.environ.get("BW_HOME")
    if not home or not shutil.which("javac"):
        return []
    jars = [str(p) for shared in Path(home).glob("bw/*/system/shared") for p in shared.glob("*.jar")]
    jars += [str(p) for lib in Path(home).glob("bw/*/system/lib/common") for p in lib.glob("org.eclipse.osgi_*.jar")]
    return jars


class ResourceReferenceTest(unittest.TestCase):
    """A field that picks another BW shared resource is bound by BW and handed to the connector."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "palette.yaml").write_text(REFERENCE_DESCRIPTOR, encoding="utf8")
        descriptor = load(root / "palette.yaml")
        cls.out = root / "ws"
        render(descriptor, cls.out)
        generate_shared_resources(descriptor, cls.out)
        cls.interface = next(cls.out.glob("**/runtime/LinkResource.java")).read_text()
        cls.impl = next(cls.out.glob("**/runtime/LinkResourceImpl.java")).read_text()
        cls.factory = next(cls.out.glob("**/runtime/LinkResourceFactory.java")).read_text()

    def test_resource_exposes_the_bound_reference(self):
        self.assertIn("ResourceReference getSslClientReference()", self.interface)
        self.assertIn("ResourceReference getIdentityReference()", self.interface)

    def test_resource_receives_bind_and_unbind_calls(self):
        self.assertIn("public void bindSslClientReference(ResourceReference reference)", self.impl)
        self.assertIn("public void unbindSslClientReference()", self.impl)
        self.assertIn("volatile ResourceReference sslClientReference", self.impl)

    def test_factory_declares_one_dependency_per_reference(self):
        self.assertEqual(self.factory.count("ResourceDependencyBuilder.builder()"), 2)
        self.assertIn('.withBindMethod("bindSslClientReference")', self.factory)
        self.assertIn('.withTargetFilter("(.name=" + sslClientName + ")")', self.factory)
        self.assertIn("ResourceReference.class", self.factory)

    def _cardinality(self, name: str) -> str:
        for block in self.factory.split("ResourceDependencyBuilder.builder()")[1:]:
            if f'.withName("{name}")' not in block:
                continue
            for cardinality in ("OPTIONAL_SINGULAR", "MANDATORY_SINGULAR"):
                if f"Cardinality.{cardinality}" in block:
                    return cardinality
        self.fail(f"no resource dependency generated for '{name}'")

    def test_optional_reference_does_not_block_the_resource(self):
        self.assertEqual(self._cardinality("sslClient"), "OPTIONAL_SINGULAR")

    def test_mandatory_reference_blocks_the_resource_until_picked(self):
        # optional defaults to false: BW keeps the resource unresolved without a pick
        self.assertEqual(self._cardinality("identity"), "MANDATORY_SINGULAR")

    def test_picked_name_comes_from_the_reference_not_the_plain_field(self):
        # Studio stores it as `.resourceref.<Attribute>.value` (or in the identity references)
        self.assertIn("referenceName(config,", self.impl)
        self.assertIn(".resourceref.", self.impl)
        self.assertIn(".identityReferences", self.impl)

    def test_activity_bundle_imports_the_package_of_the_reference_type(self):
        manifest = next(self.out.glob("*.runtime/META-INF/MANIFEST.MF"), None)
        manifests = [p.read_text() for p in self.out.glob("**/META-INF/MANIFEST.MF")
                     if ".palette." in str(p) and "sharedresource" not in str(p)]
        self.assertTrue(any('com.tibco.bw.sharedresource.runtime;version="[6.0.0,7.0.0)"' in m for m in manifests),
                        manifest)

    def test_a_resource_without_references_does_not_get_the_extra_import(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "palette.yaml").write_text(DESCRIPTOR % "", encoding="utf8")
            descriptor = load(root / "palette.yaml")
            render(descriptor, root / "ws")
            generate_shared_resources(descriptor, root / "ws")
            manifests = [p.read_text() for p in (root / "ws").glob("**/META-INF/MANIFEST.MF")
                         if ".palette." in str(p) and "sharedresource" not in str(p)]
        self.assertFalse(any('com.tibco.bw.sharedresource.runtime;version="[6.0.0,7.0.0)"' in m for m in manifests))

    @unittest.skipUnless(_bw_jars(), "needs BW_HOME and javac")
    def test_generated_resource_compiles_against_bw(self):
        sources = [str(p) for p in self.out.glob("**/sharedresource/**/runtime/*.java")]
        self.assertTrue(sources)
        with tempfile.TemporaryDirectory() as td:
            result = subprocess.run(["javac", "-proc:none", "-d", td, "-cp", os.pathsep.join(_bw_jars()), *sources],
                                    capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)


class IdentityReferenceTest(unittest.TestCase):
    """The identity viewer stores its pick in `.identityReferences`, not `.resourceref`."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = generate(Path(tmp.name), IDENTITY_EXTRA)
        cls.interface = next(cls.out.glob("**/runtime/LinkResource.java")).read_text()
        cls.impl = next(cls.out.glob("**/runtime/LinkResourceImpl.java")).read_text()
        cls.factory = next(cls.out.glob("**/runtime/LinkResourceFactory.java")).read_text()
        cls.sections = "\n".join(p.read_text() for p in cls.out.glob("**/design/sections/*.java"))

    def test_resource_exposes_the_identity_reference(self):
        self.assertIn("ResourceReference getIdentityReference()", self.interface)
        self.assertIn("public void bindIdentityReference(ResourceReference reference)", self.impl)
        self.assertIn("public void unbindIdentityReference()", self.impl)

    def test_picked_name_is_read_from_the_identity_references(self):
        self.assertIn(f'referenceName(config, "{IDENTITY_QNAME}", "identity")', self.impl)
        self.assertIn('.identityReferences', self.impl)
        self.assertIn("type.equals(pair[0])", self.impl)

    def test_factory_filters_on_the_identity_name(self):
        self.assertIn('.withName("identity")', self.factory)
        self.assertIn('.withTargetFilter("(.name=" + identityName + ")")', self.factory)
        self.assertIn('.withBindMethod("bindIdentityReference")', self.factory)
        self.assertIn("Cardinality.OPTIONAL_SINGULAR", self.factory.split('.withName("identity")')[1])

    def test_design_uses_the_native_identity_viewer(self):
        self.assertIn("IdentityReferenceViewer", self.sections)
        self.assertIn("createIdentityReferenceViewer", self.sections)
        self.assertIn("bindIndentityReference(", self.sections)
        self.assertIn('"sipResource"', self.sections)
        self.assertIn('new javax.xml.namespace.QName("http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/identity/subject", "SubjectConfiguration", "subject")',
                      self.sections)
