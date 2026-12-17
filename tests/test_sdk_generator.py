import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.sdk_generator import _replace_ids, generate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "multi-tools" / "palette.yaml"


class SdkGeneratorTest(unittest.TestCase):
    def test_two_activities_get_unique_projects(self):
        d = load(EXAMPLE)
        with tempfile.TemporaryDirectory() as tmp:
            out = generate(d, Path(tmp) / "out", Path(tmp) / "staging")
            projects = {p.name for p in out.iterdir() if p.is_dir()}
            self.assertIn("com.acme.bw.multitools.palette.multitools.design.alpha", projects)
            self.assertIn("com.acme.bw.multitools.palette.multitools.design.beta", projects)
            self.assertIn("com.acme.bw.multitools.palette.multitools.model.alpha", projects)
            self.assertIn("com.acme.bw.multitools.palette.multitools.runtime.beta", projects)
            self.assertEqual(len(projects), 12)

            alpha = out / "com.acme.bw.multitools.palette.multitools.design.alpha"
            beta = out / "com.acme.bw.multitools.palette.multitools.design.beta"
            self.assertTrue((alpha / "schema" / "AlphaSchema.xsd").is_file())
            self.assertTrue((beta / "schema" / "BetaSchema.xsd").is_file())

            # only the first design bundle owns the palette drawer
            self.assertIn("bw.multitools", (alpha / "plugin.xml").read_text())
            self.assertNotIn("com.tibco.bw.design.Palette", (beta / "plugin.xml").read_text())

            # each activity gets its own model namespace and SCR factory
            uris = []
            factories = []
            for project in out.iterdir():
                for ecore in project.rglob("*.ecore"):
                    text = ecore.read_text()
                    uris.append(text.split('nsURI="', 1)[1].split('"', 1)[0])
                for comp in project.rglob("OSGI-INF/*.xml"):
                    text = comp.read_text()
                    if "factory=" in text:
                        factories.append(text.split('factory="', 1)[1].split('"', 1)[0])
            self.assertEqual(len(uris), 2)
            self.assertEqual(len(set(uris)), 2)
            self.assertEqual(len(factories), 2)
            self.assertEqual(len(set(factories)), 2)
            for factory in factories:
                self.assertTrue(factory.startswith("com.tibco.bw.palette."), factory)

    def test_runtime_manifests_import_the_emf_packages_they_use(self):
        # Runtime code iterates repeating fields through the model's EList
        # getters, so the runtime bundle must import the EMF packages it touches
        # (a missing org.eclipse.emf.common.util showed up as
        # NoClassDefFoundError: org/eclipse/emf/common/util/EList).
        d = load(EXAMPLE)
        with tempfile.TemporaryDirectory() as tmp:
            out = generate(d, Path(tmp) / "out", Path(tmp) / "staging")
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
        d = load(EXAMPLE)
        activity = d.activities[0]
        act = activity.name.lower()
        base = d.palette.package
        pal = d.palette.name.lower()
        text = f"{base}.palette.{pal}.design.{act}.Section {base}.palette.{pal}.design"
        out = _replace_ids(text, d, activity)
        self.assertIn(f"{base}.palette.{pal}.design.{act}.Section", out)
        self.assertIn(f"{base}.palette.{pal}.design.{act}", out)
        self.assertNotIn(f".{act}.{act}", out)


if __name__ == "__main__":
    unittest.main()
