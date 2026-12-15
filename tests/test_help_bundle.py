"""Studio help bundle: Eclipse TOC/contexts help + BW Help view wiring.

Generated output for a palette with two activities and one shared
resource must contain a `<package>.palette.<name>.help` bundle whose
plugin.xml registers an `org.eclipse.help.toc`, Eclipse contexts and a
`com.tibco.bw.design.BWContextHelp` plugin (the mechanism BW's process
editor uses to show an activity's topic in the BW Help view), whose TOC
and contexts point at docgen pages that all exist with relative links,
and which the design feature includes so p2 installs it with the palette.
The standalone `palettekit docs` output must stay free of the cshid
redirect script (that script is added only to the help bundle copy and
to the palette distribution's doc/index.html written by `build`).
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from palettekit import build as buildmod
from palettekit import help_bundle
from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.docgen import render_docs
from palettekit.verify import verify_workspace
from tests.bwenv import bw_home

DESCRIPTOR = """
palette:
  name: HelpTools
  displayName: Help Tools
  package: com.acme.bw.helptools
  namespace: http://ns.example.com/bw/palette/helptools
  version: 1.0.0
  provider: ACME Corp
  documentation:
    overview: Tools for help integration tests.
activities:
  - name: FetchAlpha
    description: Fetches an alpha record.
    documentation: Longer alpha text.
    property:
      name: endpoint
      label: Endpoint
      default: "https://example.invalid"
    input:
      - { name: key, type: string }
    output:
      - { name: value, type: string }
  - name: StoreBeta
    description: Stores a beta record.
    kind: async
    resource: ApiConnection
    input:
      - { name: value, type: string }
    output:
      - { name: stored, type: boolean }
sharedResources:
  - name: ApiConnection
    displayName: API Connection
    fields:
      - { name: baseUrl, type: string, default: "https://example.invalid" }
"""

BUNDLE = "com.acme.bw.helptools.palette.helptools.help"
BW_HOME = bw_home()


def _generate(root: Path) -> Path:
    desc = root / "palette.yaml"
    desc.write_text(DESCRIPTOR, encoding="utf-8")
    out = root / "out"
    code = cli_main(["generate", "-d", str(desc), "-o", str(out)])
    assert code == 0, f"generate failed rc={code}"
    return out / "workspace"


def _ext_point_text(plugin_xml: Path, point: str) -> str:
    root = ET.parse(plugin_xml).getroot()
    for ext in root.iter("extension"):
        if ext.get("point") == point:
            return ET.tostring(ext, encoding="unicode")
    return ""


class HelpBundleGenerateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.root = Path(cls._td.name)
        cls.workspace = _generate(cls.root)
        cls.descriptor = load(cls.root / "palette.yaml")

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def setUp(self):
        cls = type(self)
        self.root = cls.root
        self.workspace = cls.workspace
        self.bundle = self.workspace / BUNDLE
        self.descriptor = cls.descriptor

    def test_bundle_files_exist(self):
        for rel in ("plugin.xml", "toc.xml", "contexts.xml", "plugin.properties",
                    "build.properties", "META-INF/MANIFEST.MF", ".project",
                    ".classpath", "index.html", "style.css",
                    "activity-fetchalpha.html", "activity-storebeta.html",
                    "resource-apiconnection.html", "installation.html",
                    "getting-started.html", "error-codes.html",
                    "log-levels.html", "troubleshooting.html"):
            self.assertTrue((self.bundle / rel).is_file(), rel)

    def test_plugin_xml_extensions(self):
        xml = _ext_point_text(self.bundle / "plugin.xml", "org.eclipse.help.toc")
        self.assertIn('file="toc.xml"', xml)
        xml = _ext_point_text(self.bundle / "plugin.xml", "org.eclipse.help.contexts")
        self.assertIn('file="contexts.xml"', xml)

    def test_bw_context_help_matches_palette_drawer_product_id(self):
        drawer = None
        for plugin_xml in sorted(self.workspace.glob("*.design*/plugin.xml")):
            match = re.search(r'productID="([^"]+)"',
                              plugin_xml.read_text(encoding="utf-8"))
            if match:
                drawer = match
                break
        self.assertIsNotNone(drawer)
        xml = _ext_point_text(self.bundle / "plugin.xml", "com.tibco.bw.design.BWContextHelp")
        plugin = ET.fromstring(xml).find("plugin")
        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.get("id"), drawer.group(1))
        self.assertEqual(plugin.get("id"), "bw.helptools.product")
        # BW_HOME is only known at build time: generation leaves a token.
        self.assertEqual(plugin.get("defaultURL"),
                         help_bundle.PALETTE_DOC_URL_TOKEN + "/doc/index.html")

    def test_toc_topics_all_exist(self):
        toc = ET.parse(self.bundle / "toc.xml").getroot()
        hrefs = [t.get("href") for t in toc.iter("topic") if t.get("href")]
        for expected in ("index.html", "installation.html", "getting-started.html",
                         "activity-fetchalpha.html", "activity-storebeta.html",
                         "resource-apiconnection.html"):
            self.assertIn(expected, hrefs)
        for href in hrefs:
            self.assertTrue((self.bundle / href).is_file(), href)

    def test_contexts_topics_all_exist(self):
        ctx = ET.parse(self.bundle / "contexts.xml").getroot()
        ids = {c.get("id"): c for c in ctx.iter("context")}
        self.assertEqual(set(ids), {"overview", "activity.fetchalpha",
                                    "activity.storebeta", "resource.apiconnection"})
        for context in ids.values():
            for topic in context.iter("topic"):
                self.assertTrue((self.bundle / topic.get("href")).is_file(),
                                topic.get("href"))

    def test_pages_have_only_relative_links(self):
        for page in sorted(self.bundle.glob("*.html")):
            text = page.read_text(encoding="utf-8")
            for href in re.findall(r'(?:href|src)="([^"]+)"', text):
                self.assertFalse(href.startswith(("http://", "https://", "//")),
                                 f"{page.name}: {href}")
                target = href.split("#", 1)[0]
                if target:
                    self.assertTrue((self.bundle / target).is_file(),
                                    f"{page.name}: {href}")

    def test_manifest_and_build_properties(self):
        manifest = (self.bundle / "META-INF" / "MANIFEST.MF").read_text(encoding="utf-8")
        self.assertIn(f"Bundle-SymbolicName: {BUNDLE}", manifest)
        self.assertIn("Bundle-Version: 1.0.0.qualifier", manifest)
        self.assertIn("Bundle-Vendor: %providerName", manifest)
        props = (self.bundle / "build.properties").read_text(encoding="utf-8")
        for token in ("plugin.xml", "toc.xml", "contexts.xml", "META-INF/"):
            self.assertIn(token, props)
        self.assertIn("*.html", props)
        plugin_props = (self.bundle / "plugin.properties").read_text(encoding="utf-8")
        self.assertIn("pluginName = Help Tools Help", plugin_props)

    def test_design_feature_includes_help_bundle(self):
        features = sorted(p for p in self.workspace.iterdir()
                          if p.is_dir() and ".design.feature" in p.name
                          and ".sharedresource." not in p.name)
        self.assertTrue(features)
        root = ET.parse(features[0] / "feature.xml").getroot()
        plugins = {p.get("id"): p.get("version") for p in root.iter("plugin")}
        self.assertEqual(plugins.get(BUNDLE), "1.0.0.qualifier")

    def test_cshid_mapping_and_bundle_index_script(self):
        expected = {
            "bw_helptools_bw_helptools_fetchalpha": "activity-fetchalpha.html",
            "bw_helptools_bw_helptools_storebeta": "activity-storebeta.html",
        }
        self.assertEqual(help_bundle.cshid_map(self.descriptor), expected)
        index = (self.bundle / "index.html").read_text(encoding="utf-8")
        self.assertIn("cshid", index)
        self.assertIn("activity-fetchalpha.html", index)

    def test_standalone_docs_output_unchanged(self):
        pages = render_docs(self.descriptor)
        self.assertNotIn("cshid", pages["index.html"])
        # Every bundle page except index.html is the docgen page verbatim;
        # index.html differs only by the injected cshid script.
        for name, content in pages.items():
            bundle_text = (self.bundle / name).read_text(encoding="utf-8")
            if name == "index.html":
                script = help_bundle.cshid_script(self.descriptor)
                self.assertEqual(bundle_text.replace(script + "\n", ""), content, name)
            else:
                self.assertEqual(bundle_text, content, name)

    def test_verify_rejects_unfinalized_token_then_passes(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td) / "workspace"
            shutil.copytree(self.workspace, workspace)
            with self.assertRaises(SystemExit) as caught:
                verify_workspace(workspace)
            self.assertIn("BW_PALETTE_DOC_URL", str(caught.exception))
            buildmod.finalize_versions(workspace, "202601010000")
            buildmod.finalize_help_urls(workspace, BW_HOME or Path("/bw"),
                                        self.descriptor)
            verify_workspace(workspace)  # must not raise
            text = (workspace / BUNDLE / "plugin.xml").read_text(encoding="utf-8")
            self.assertNotIn(help_bundle.PALETTE_DOC_URL_TOKEN, text)

    def test_verify_rejects_help_bundle_missing_from_feature(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td) / "workspace"
            shutil.copytree(self.workspace, workspace)
            features = sorted(p for p in workspace.iterdir()
                              if p.is_dir() and ".design.feature" in p.name
                              and ".sharedresource." not in p.name)
            feature_xml = features[0] / "feature.xml"
            text = feature_xml.read_text(encoding="utf-8")
            text = re.sub(r'\s*<plugin\s+id="' + re.escape(BUNDLE) + r'".*?/>', "", text, flags=re.S)
            feature_xml.write_text(text, encoding="utf-8")
            buildmod.finalize_versions(workspace, "202601010000")
            buildmod.finalize_help_urls(workspace, BW_HOME or Path("/bw"), self.descriptor)
            with self.assertRaises(SystemExit) as caught:
                verify_workspace(workspace)
            self.assertIn("not included in any design feature", str(caught.exception))

    def test_single_activity_palette_also_gets_help_bundle(self):
        single = """
palette:
  name: SoloTools
  package: com.acme.bw.solotools
  version: 2.1.0
  provider: ACME
activities:
  - name: Only
    description: The only activity.
    output:
      - { name: ok, type: boolean }
"""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(single, encoding="utf-8")
            out = root / "out"
            self.assertEqual(cli_main(["generate", "-d", str(desc), "-o", str(out)]), 0)
            bundle = out / "workspace" / "com.acme.bw.solotools.palette.solotools.help"
            self.assertTrue((bundle / "toc.xml").is_file())
            feature = (out / "workspace"
                       / "com.acme.bw.solotools.palette.solotools.design.feature"
                       / "feature.xml").read_text(encoding="utf-8")
            self.assertIn('id="com.acme.bw.solotools.palette.solotools.help"', feature)
            self.assertIn('version="2.1.0.qualifier"', feature)


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class HelpBundleBuildTest(unittest.TestCase):
    def test_full_build_with_bw_home(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            palette = buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)

            jars = sorted((palette / "design" / "plugins").glob(f"{BUNDLE}_*.jar"))
            self.assertEqual(len(jars), 1, jars)
            with zipfile.ZipFile(jars[0]) as zf:
                names = zf.namelist()
                for expected in ("plugin.xml", "toc.xml", "contexts.xml",
                                 "index.html", "activity-fetchalpha.html",
                                 "resource-apiconnection.html"):
                    self.assertIn(expected, names)
                plugin_xml = zf.read("plugin.xml").decode("utf-8")
            expected_url = ("file://" + str(BW_HOME / "bw" / "palettes" / "helptools"
                                            / "1.0.0" / "doc" / "index.html").replace("\\", "/"))
            self.assertIn(f'defaultURL="{expected_url}"', plugin_xml)
            self.assertNotIn(help_bundle.PALETTE_DOC_URL_TOKEN, plugin_xml)

            feature_texts = [p.read_text(encoding="utf-8") for p in
                             (palette / "design" / "features").glob("*/feature.xml")]
            self.assertTrue(any(f'id="{BUNDLE}"' in t for t in feature_texts))

            index = (palette / "doc" / "index.html").read_text(encoding="utf-8")
            self.assertIn("cshid", index)
            self.assertIn("activity-storebeta.html", index)

            manifest = (root / "build" / "dist" / "build-manifest.json").read_text()
            self.assertIn(BUNDLE, manifest)


if __name__ == "__main__":
    unittest.main()
