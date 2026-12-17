import io
import re
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.sdk_generator import _replace_ids, generate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "multi-tools" / "palette.yaml"
SINGLE = ROOT / "examples" / "demo-tools" / "palette.yaml"


def _manifest(project: Path) -> str:
    return (project / "META-INF" / "MANIFEST.MF").read_text()


class SdkGeneratorTest(unittest.TestCase):
    def generate(self, descriptor_path: Path) -> tuple:
        descriptor = load(descriptor_path)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = generate(descriptor, Path(tmp.name) / "out", Path(tmp.name) / "staging")
        return descriptor, out

    def test_two_activities_keep_one_model_and_one_runtime_bundle(self):
        descriptor, out = self.generate(EXAMPLE)
        base = descriptor.palette.package
        pal = descriptor.palette.name.lower()
        projects = {p.name for p in out.iterdir() if p.is_dir()}
        self.assertEqual(projects, {
            f"{base}.palette.{pal}.design.alpha",
            f"{base}.palette.{pal}.design.beta",
            f"{base}.palette.{pal}.design.feature.alpha",
            f"{base}.palette.{pal}.design.feature.beta",
            f"{base}.palette.{pal}.model",
            f"{base}.palette.{pal}.model.feature",
            f"{base}.palette.{pal}.runtime",
            f"{base}.palette.{pal}.runtime.feature",
        })

        alpha = out / f"{base}.palette.{pal}.design.alpha"
        beta = out / f"{base}.palette.{pal}.design.beta"
        self.assertTrue((alpha / "schema" / "AlphaSchema.xsd").is_file())
        self.assertTrue((beta / "schema" / "BetaSchema.xsd").is_file())

        # only the first design bundle owns the palette drawer
        self.assertIn("bw.multitools", (alpha / "plugin.xml").read_text())
        self.assertNotIn("com.tibco.bw.design.Palette", (beta / "plugin.xml").read_text())

    def test_one_capability_per_merged_bundle(self):
        descriptor, out = self.generate(EXAMPLE)
        base = descriptor.palette.package
        pal = descriptor.palette.name.lower()
        model = _manifest(out / f"{base}.palette.{pal}.model")
        runtime = _manifest(out / f"{base}.palette.{pal}.runtime")
        self.assertEqual(model.count("Provide-Capability:"), 1)
        self.assertEqual(runtime.count("Provide-Capability:"), 1)
        self.assertIn(f"Provide-Capability: com.tibco.bw.model; name=bw.{pal}", model)
        self.assertIn(f"Provide-Capability: com.tibco.bw.palette; name=bw.{pal}", runtime)

    def test_service_component_lists_every_activity(self):
        descriptor, out = self.generate(EXAMPLE)
        runtime = out / f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.runtime"
        manifest = _manifest(runtime)
        for activity in descriptor.activities:
            entry = f"OSGI-INF/{activity.name.lower()}.xml"
            self.assertIn(entry, manifest)
            self.assertTrue((runtime / entry).is_file(), entry)

    def test_model_bundle_holds_every_activity_namespace(self):
        descriptor, out = self.generate(EXAMPLE)
        model = out / f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.model"
        uris = set()
        for ecore in model.rglob("*.ecore"):
            uris.add(ecore.read_text().split('nsURI="', 1)[1].split('"', 1)[0])
        self.assertEqual(uris, {f"{descriptor.palette.namespace}/{a.name}"
                                for a in descriptor.activities})
        plugin_xml = (model / "plugin.xml").read_text()
        for uri in uris:
            self.assertIn(f'uri="{uri}"', plugin_xml)
        exports = _manifest(model)
        for activity in descriptor.activities:
            self.assertIn(
                f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}"
                f".model.{activity.name.lower()}.{descriptor.palette.name.lower()}", exports)

    def test_messages_properties_lives_beside_messages_class(self):
        _descriptor, out = self.generate(EXAMPLE)
        sources = [p for p in out.rglob("Messages.java")]
        self.assertTrue(sources)
        for source in sources:
            self.assertTrue((source.parent / "messages.properties").is_file(), source)

    def test_no_per_activity_model_or_runtime_bundle_names(self):
        descriptor, out = self.generate(EXAMPLE)
        base = descriptor.palette.package
        pal = descriptor.palette.name.lower()
        names = set()
        for activity in descriptor.activities:
            act = activity.name.lower()
            for kind in ("model", "runtime"):
                names |= {f"{base}.palette.{pal}.{kind}.{act}",
                          f"{base}.palette.{pal}.{kind}.feature.{act}"}
        stale = re.compile(
            "(?:" + "|".join(re.escape(n) for n in sorted(names)) + r")(?![\w.])")

        def manifest_refs(text: str) -> list[str]:
            # Only bundle-level headers count: Export-Package/Import-Package
            # legitimately name per-activity Java packages.
            refs, header = [], ""
            for line in text.replace("\r\n", "\n").split("\n"):
                if line.startswith(" ") and header:
                    if header.lower() in ("require-bundle", "fragment-host"):
                        refs += stale.findall(line)
                elif ":" in line:
                    header = line.split(":", 1)[0]
                    if header.lower() in ("require-bundle", "fragment-host"):
                        refs += stale.findall(line)
            return refs

        for path in out.rglob("*"):
            if not path.is_file():
                continue
            if path.name == "MANIFEST.MF":
                self.assertEqual(manifest_refs(path.read_text()), [], path)
            elif path.suffix in {".xml", ".properties", ".project", ".classpath"}:
                text = path.read_text(errors="ignore")
                self.assertIsNone(stale.search(text), path)
        for project in out.iterdir():
            self.assertIsNone(stale.fullmatch(project.name), project)

    def test_single_activity_keeps_the_plain_layout(self):
        # One activity: the pre-PR single-activity layout must be kept - plain
        # bundle names, palette-level namespace and Java package, no
        # .model.<activity> / .runtime.<activity> bundles.
        descriptor = load(SINGLE)
        self.assertEqual(len(descriptor.activities), 1)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "out"
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc = cli_main(["generate", "-d", str(SINGLE), "-o", str(out)])
        self.assertEqual(rc, 0)
        workspace = out / "workspace"
        base = descriptor.palette.package
        pal = descriptor.palette.name.lower()
        act = descriptor.activities[0].name.lower()
        projects = {p.name for p in workspace.iterdir() if p.is_dir()}
        for name in (f"{base}.palette.{pal}.design",
                     f"{base}.palette.{pal}.design.feature",
                     f"{base}.palette.{pal}.model",
                     f"{base}.palette.{pal}.model.feature",
                     f"{base}.palette.{pal}.runtime",
                     f"{base}.palette.{pal}.runtime.feature"):
            self.assertIn(name, projects)
        for kind in ("design", "model", "runtime"):
            self.assertNotIn(f"{base}.palette.{pal}.{kind}.{act}", projects)
        # palette-level namespace, plain model package
        ecore = next((workspace / f"{base}.palette.{pal}.model").rglob("*.ecore"))
        self.assertIn(f'nsURI="{descriptor.palette.namespace}"', ecore.read_text())
        self.assertNotIn(f"{base}.palette.{pal}.model.{act}", ecore.read_text())
        plugin_xml = (workspace / f"{base}.palette.{pal}.model" / "plugin.xml").read_text()
        self.assertIn(f'uri="{descriptor.palette.namespace}"', plugin_xml)
        self.assertNotIn(f"{base}.palette.{pal}.model.{act}", plugin_xml)
        # plain runtime package (no activity segment)
        runtime_src = workspace / f"{base}.palette.{pal}.runtime" / "src"
        java = [p for p in runtime_src.rglob("*.java")]
        self.assertTrue(java)
        self.assertFalse(any(p.parent.name == act for p in java), java)
        self.assertTrue(any(p.name.endswith("SynchronousActivity.java") for p in java))

    def test_runtime_manifest_imports_the_emf_packages_it_uses(self):
        # Runtime code iterates repeating fields through the model's EList
        # getters, so the runtime bundle must import the EMF packages it touches
        # (a missing org.eclipse.emf.common.util showed up as
        # NoClassDefFoundError: org/eclipse/emf/common/util/EList).
        _descriptor, out = self.generate(EXAMPLE)
        manifests = [p / "META-INF" / "MANIFEST.MF" for p in out.iterdir()
                     if p.is_dir() and ".runtime" in p.name
                     and (p / "META-INF" / "MANIFEST.MF").is_file()]
        self.assertTrue(manifests)
        for manifest in manifests:
            text = manifest.read_text()
            for pkg in ("org.eclipse.emf.common;", "org.eclipse.emf.common.notify;",
                        "org.eclipse.emf.common.util;", "org.eclipse.emf.ecore;",
                        "org.eclipse.emf.ecore.util;"):
                self.assertIn(pkg, text, f"{pkg} missing from {manifest}")

    def test_id_rewrite_does_not_double_suffix(self):
        descriptor = load(EXAMPLE)
        activity = descriptor.activities[0]
        act = activity.name.lower()
        base = descriptor.palette.package
        pal = descriptor.palette.name.lower()
        text = f"{base}.palette.{pal}.design.{act}.Section {base}.palette.{pal}.design"
        out = _replace_ids(text, descriptor, activity)
        self.assertIn(f"{base}.palette.{pal}.design.{act}.Section", out)
        self.assertIn(f"{base}.palette.{pal}.design.{act}", out)
        self.assertNotIn(f".{act}.{act}", out)


if __name__ == "__main__":
    unittest.main()
