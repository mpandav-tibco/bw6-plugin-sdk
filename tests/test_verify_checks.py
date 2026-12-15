"""Characterization tests for individual verify_workspace checks.

These pin branches that the pre-existing verify tests did not reach:
invalid XML in each position, placeholder/qualifier scanning (including
the second .qualifier scan), SCR factory/implementation variants,
ActivityTypeConfigEMF lookups and bundle-structure rules.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import verify as verify_mod
from palettekit.verify import verify_workspace


def write_file(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class PlaceholderQualifierTest(unittest.TestCase):
    def test_placeholder_once_and_qualifier_twice(self):
        # Check 1 reports both; the later dedicated .qualifier scan (check 5)
        # reports the .qualifier a second time.
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            write_file(ws, "bad.txt", "hello @@OOPS@@ .qualifier")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertEqual(msg.count("unresolved placeholder"), 1)
            self.assertEqual(msg.count("unresolved .qualifier"), 2)
            self.assertLess(msg.index("unresolved placeholder"), msg.index("unresolved .qualifier"))

    def test_binary_png_content_is_ignored_by_both_scans(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            write_file(ws, "img.png", "@@OOPS@@ .qualifier")
            out = io.StringIO()
            with redirect_stdout(out):
                verify_workspace(ws)
            self.assertIn("workspace verification passed", out.getvalue())

    def test_gif_qualifier_reported_only_by_second_scan(self):
        # .gif is binary for check 1 but not in check 5's smaller skip set.
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            write_file(ws, "img.gif", "@@OOPS@@ .qualifier")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertEqual(msg.count("unresolved .qualifier"), 1)
            self.assertNotIn("unresolved placeholder", msg)

    def test_unreadable_file_oserror_propagates_from_second_scan(self):
        # Check 1 swallows OSError per file, but check 5 reads without a
        # guard, so the OSError escapes instead of becoming a SystemExit.
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            write_file(ws, "bad.txt", "hello")
            with mock.patch.object(verify_mod, "_read", side_effect=OSError("boom-read")), \
                    self.assertRaises(OSError) as ctx:
                verify_workspace(ws)
            self.assertIn("boom-read", str(ctx.exception))


class XsdCheckTest(unittest.TestCase):
    def test_invalid_xsd_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            bad = write_file(ws, "schema/Bad.xsd", "<xsd:schema><unclosed")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn(f"invalid XSD {bad}:", str(ctx.exception))

    def test_unnamed_and_non_element_names_do_not_count_as_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            write_file(ws, "schema/Ok.xsd",
                       '<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema">'
                       "<xsd:element/><xsd:element/>"
                       '<xsd:complexType name="A"/><xsd:complexType name="A"/>'
                       '<xsd:element name="A"/>'
                       "</xsd:schema>")
            verify_workspace(ws)


class ScrCheckTest(unittest.TestCase):
    def component(self, ws: Path, body: str) -> Path:
        return write_file(ws, "proj/OSGI-INF/comp.xml", body)

    def test_invalid_component_xml_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            comp = self.component(ws, "<component><implementation")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn(f"invalid component XML {comp}:", str(ctx.exception))

    def test_bw_palette_factory_prefix_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.component(ws, '<component factory="bw.palette.acme.Echo"/>')
            verify_workspace(ws)

    def test_missing_factory_and_missing_implementation_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.component(ws, "<component/>")
            verify_workspace(ws)

    def test_implementation_without_class_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.component(ws, '<component factory="com.tibco.bw.palette.acme.Echo">'
                               "<implementation/></component>")
            verify_workspace(ws)

    def test_implementation_class_as_class_file_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.component(ws, '<component factory="com.tibco.bw.palette.acme.Echo">'
                               '<implementation class="com.acme.Echo"/></component>')
            write_file(ws, "proj/com/acme/Echo.class", "")
            verify_workspace(ws)

    def test_implementation_class_missing_everywhere_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            comp = self.component(ws, '<component factory="com.tibco.bw.palette.acme.Missing">'
                                      '<implementation class="com.acme.Missing"/></component>')
            bundle = ws / "proj"
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertIn(f"SCR component {comp} references com.acme.Missing", msg)
            self.assertIn(f"but the class is not in {bundle}", msg)


class PluginEcoreCheckTest(unittest.TestCase):
    def plugin(self, ws: Path, body: str) -> Path:
        return write_file(ws, "proj/plugin.xml", body)

    def test_invalid_plugin_xml_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            bad = self.plugin(ws, "<plugin><extension")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn(f"invalid plugin.xml {bad}:", str(ctx.exception))

    def test_config_without_eclass_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.plugin(ws, '<plugin><extension>'
                            '<config activityTypeID="bw.acme.echo"/>'
                            "</extension></plugin>")
            verify_workspace(ws)

    def test_eclass_not_found_fails_with_nsuri_and_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            bad = self.plugin(ws, '<plugin><extension>'
                                  '<config eClassName="Echo" ePackageNSURI="http://ns.acme.com/acme"/>'
                                  "</extension></plugin>")
            write_file(ws, "proj/model/acme.ecore",
                       '<EPackage nsURI="http://ns.acme.com/acme">'
                       '<eClassifiers name="Other"/></EPackage>')
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertIn(f"ActivityTypeConfigEMF in {bad} references "
                          "http://ns.acme.com/acme#Echo", msg)
            self.assertIn("no matching ecore class was found", msg)

    def test_eclass_found_without_nsuri_and_with_empty_nsuri(self):
        for nsuri_attr in ("", ' ePackageNSURI=""'):
            with self.subTest(nsuri_attr=nsuri_attr), tempfile.TemporaryDirectory() as tmp:
                ws = Path(tmp) / "ws"
                self.plugin(ws, f'<plugin><extension>'
                                f'<config eClassName="Echo"{nsuri_attr}/>'
                                "</extension></plugin>")
                write_file(ws, "proj/model/acme.ecore",
                           '<EPackage nsURI="http://other.example/x">'
                           '<eClassifiers name="Echo"/></EPackage>')
                verify_workspace(ws)

    def test_nsuri_mismatch_fails_even_when_eclass_name_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            self.plugin(ws, '<plugin><extension>'
                            '<config eClassName="Echo" ePackageNSURI="http://ns.acme.com/acme"/>'
                            "</extension></plugin>")
            write_file(ws, "proj/model/acme.ecore",
                       '<EPackage nsURI="http://other.example/x">'
                       '<eClassifiers name="Echo"/></EPackage>')
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn("http://ns.acme.com/acme#Echo", str(ctx.exception))


class BundleStructureCheckTest(unittest.TestCase):
    def manifest_project(self, ws: Path, name: str, body: str) -> Path:
        return write_file(ws, f"{name}/META-INF/MANIFEST.MF", body)

    def test_missing_bundle_symbolic_name_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            mf = self.manifest_project(ws, "plain", "Bundle-Version: 1.0.0\n")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertIn(f"missing Bundle-SymbolicName in {mf}", msg)
            self.assertNotIn("missing Bundle-Version", msg)

    def test_missing_bundle_version_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            mf = self.manifest_project(ws, "plain", "Bundle-SymbolicName: com.acme.plain\n")
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertIn(f"missing Bundle-Version in {mf}", msg)
            self.assertNotIn("missing Bundle-SymbolicName", msg)

    def test_plain_project_without_manifest_passes_bundle_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            write_file(ws, "plain/readme.txt", "hello")
            verify_workspace(ws)

    def test_feature_projects_skip_design_and_runtime_requirements(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            (ws / "thing.feature.design").mkdir(parents=True)
            (ws / "thing.feature.runtime").mkdir(parents=True)
            verify_workspace(ws)

    def test_design_suffix_and_design_middle_missing_plugin_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            (ws / "a.design").mkdir(parents=True)
            (ws / "b.design.extra").mkdir(parents=True)
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertEqual(msg.count("missing plugin.xml in design project"), 2)
            self.assertIn(f"missing plugin.xml in design project {ws / 'a.design'}", msg)
            self.assertIn(f"missing plugin.xml in design project {ws / 'b.design.extra'}", msg)

    def test_designx_name_does_not_trigger_design_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            (ws / "a.designx").mkdir(parents=True)
            verify_workspace(ws)

    def test_empty_design_project_dir_is_checked_from_top_level_listing(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            (ws / "empty.design").mkdir(parents=True)
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn("missing plugin.xml in design project", str(ctx.exception))

    def test_runtime_suffix_and_runtime_middle_missing_osgi_descriptor(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            (ws / "a.runtime").mkdir(parents=True)
            (ws / "b.runtime.extra" / "OSGI-INF").mkdir(parents=True)
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            msg = str(ctx.exception)
            self.assertEqual(msg.count("missing OSGI-INF component descriptor in runtime project"), 2)

    def test_runtime_project_with_osgi_descriptor_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            write_file(ws, "a.runtime/OSGI-INF/comp.xml", "<component/>")
            verify_workspace(ws)

    def test_top_level_file_named_like_design_project_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir(parents=True)
            write_file(ws, "fake.design", "not a directory")
            verify_workspace(ws)


if __name__ == "__main__":
    unittest.main()
