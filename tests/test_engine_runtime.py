import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from palettekit.engine_config import (
    _extend_base_config,
    _name_from_reference,
    stage_app_projects,
    unescape_osgi_entry,
)
from palettekit.engine_control import classify_engine_line
from palettekit.engine_suite import parse_bwt, suite_from_bwt_files, suite_to_xml


def make_bundle(path: Path, symbolic: str, version: str = "1.0.0") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "META-INF/MANIFEST.MF",
            f"Manifest-Version: 1.0\nBundle-SymbolicName: {symbolic}\nBundle-Version: {version}\n",
        )


def make_project(path: Path, symbolic: str, headers: str = "") -> Path:
    (path / "META-INF").mkdir(parents=True)
    (path / "META-INF" / "MANIFEST.MF").write_text(
        "Manifest-Version: 1.0\n"
        f"Bundle-SymbolicName: {symbolic}\n"
        "Bundle-Version: 1.0.0.qualifier\n"
        f"{headers}"
    )
    return path


class EngineControlTest(unittest.TestCase):
    def test_ready_line_for_any_app(self):
        line = "TIBCO-THOR-FRWK-300006: Started BW Application [GraphQLDemo.application:1.0.0]"
        self.assertEqual(classify_engine_line(line), "ready")

    def test_ready_line_matches_requested_app(self):
        line = "TIBCO-THOR-FRWK-300006: Started BW Application [GraphQLDemo.application:1.0.0]"
        self.assertEqual(classify_engine_line(line, ["GraphQLDemo", "GraphQLDemo.application"]), "ready")

    def test_ready_line_for_other_app_is_not_success(self):
        line = "TIBCO-THOR-FRWK-300006: Started BW Application [CircuitBreakerDemo.application:1.0.0]"
        self.assertEqual(classify_engine_line(line, ["GraphQLDemo.application"]), "started-other")

    def test_impaired_line(self):
        line = "TIBCO-THOR-FRWK-300019: Application [GraphQLDemo.application] is impaired"
        self.assertEqual(classify_engine_line(line), "impaired")

    def test_unrelated_line(self):
        self.assertIsNone(classify_engine_line("INFO something else"))


class OsgiEntryTest(unittest.TestCase):
    def test_unescape_studio_style_entry(self):
        self.assertEqual(
            unescape_osgi_entry(r"reference\:file\:/tmp/com.acme.bundle_1.0.0.jar@start"),
            "reference:file:/tmp/com.acme.bundle_1.0.0.jar@start",
        )

    def test_unescape_plain_entry(self):
        self.assertEqual(unescape_osgi_entry("reference:file:/tmp/x_1.0.0.jar@start"),
                         "reference:file:/tmp/x_1.0.0.jar@start")

    def test_name_from_escaped_reference(self):
        self.assertEqual(
            _name_from_reference(r"reference\:file\:/tmp/com.acme.bundle_1.0.0.jar@start"),
            "com.acme.bundle",
        )


class ExtendBaseConfigTest(unittest.TestCase):
    def _base_config(self, workspace: Path) -> Path:
        cfg = workspace / ".metadata" / ".plugins" / "org.eclipse.pde.core" / "BWApplication"
        cfg.mkdir(parents=True)
        path = cfg / "config.ini"
        path.write_text(
            "# studio config\n"
            "osgi.bundles="
            rf"reference\:file\:{workspace.as_posix()}/OldApp.application@start,"
            rf"reference\:file\:{workspace.as_posix()}/OldApp,"
            r"reference\:file\:/tmp/system/com.acme.platform_1.0.0.jar@start" "\n"
            "osgi.bundles.defaultStartLevel=5\n"
            "osgi.configuration.cascaded=false\n"
        )
        return path

    def test_removes_workspace_apps_and_adds_palette_and_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "ws"
            workspace.mkdir()
            base = self._base_config(workspace)

            tibco_home = root / "tibco"
            bw = tibco_home / "bw" / "6.12"
            palette_root = root / "palettes" / "graphql" / "1.0.0"
            palette_bundle = palette_root / "runtime" / "plugins" / "com.acme.graphql.runtime_1.0.0.jar"
            make_bundle(palette_bundle, "com.acme.graphql.runtime")
            links = bw / "ext" / "palettes"
            links.mkdir(parents=True)
            (links / "com.acme.graphql.graphql.link").write_text(
                f"name=GraphQL\nlocation={palette_root.resolve().as_uri()}/\n"
            )

            app = make_project(root / "apps" / "GraphQLDemo", "GraphQLDemo",
                               "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
            config_dir = root / "config"
            fake_boot = root / "plugins" / "com.palettekit.engine.bootstrap_1.0.0.jar"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=fake_boot):
                _extend_base_config(base, config_dir, [app], tibco_home, "bw/6.12",
                                    workspace=workspace)

            ini = (config_dir / "config.ini").read_text()
            self.assertNotIn("OldApp", ini)
            self.assertIn("com.acme.platform_1.0.0.jar", ini)
            self.assertIn("com.acme.graphql.runtime_1.0.0.jar", ini)
            self.assertIn("GraphQLDemo", ini)
            self.assertIn("com.palettekit.engine.bootstrap", ini)
            # system properties from the Studio config are preserved
            self.assertIn("osgi.bundles.defaultStartLevel=5", ini)
            self.assertIn("osgi.configuration.cascaded=false", ini)

            dev = (config_dir / "dev.properties").read_text()
            self.assertIn("@ignoredot@=true", dev)
            self.assertIn(f"GraphQLDemo={app.resolve().as_posix()}", dev)

    def test_duplicate_palette_bundle_kept_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "ws"
            workspace.mkdir()
            base = self._base_config(workspace)
            tibco_home = root / "tibco"
            bw = tibco_home / "bw" / "6.12"
            palette_root = root / "palettes" / "graphql" / "1.0.0"
            palette_bundle = palette_root / "runtime" / "plugins" / "com.acme.graphql.runtime_1.0.0.jar"
            make_bundle(palette_bundle, "com.acme.graphql.runtime")
            links = bw / "ext" / "palettes"
            links.mkdir(parents=True)
            for name in ("a.link", "b.link"):
                (links / name).write_text(f"location=file:{palette_root}/\n")
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                _extend_base_config(base, config_dir, [], tibco_home, "bw/6.12",
                                    workspace=workspace)
            ini = (config_dir / "config.ini").read_text()
            self.assertEqual(ini.count("com.acme.graphql.runtime_1.0.0.jar"), 1)


class StageAppProjectsTest(unittest.TestCase):
    def test_module_gets_wsdl_and_core_model_wiring(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = make_project(root / "GraphQLDemo", "GraphQLDemo",
                                  "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
            (module / "Processes").mkdir()
            (module / "Processes" / "Main.bwp").write_text("<process/>")
            app = make_project(root / "GraphQLDemo.application", "GraphQLDemo.application",
                               "TIBCO-BW-Application: META-INF/TIBCO.xml\n")
            staged = stage_app_projects([module, app], root / "staged")
            self.assertEqual(len(staged), 2)
            module_manifest = (root / "staged" / "GraphQLDemo" / "META-INF" / "MANIFEST.MF").read_text()
            self.assertIn("Import-Package: org.eclipse.wst.wsdl", module_manifest)
            self.assertIn("Require-Bundle: com.tibco.bw.core.model", module_manifest)
            self.assertTrue((root / "staged" / "GraphQLDemo" / "Processes" / "Main.bwp").exists())
            app_manifest = (root / "staged" / "GraphQLDemo.application" / "META-INF" / "MANIFEST.MF").read_text()
            self.assertNotIn("org.eclipse.wst.wsdl", app_manifest)

    def test_existing_imports_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = make_project(root / "M", "M",
                                  "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n"
                                  "Import-Package: com.acme.other\n")
            staged = stage_app_projects([module], root / "staged")
            manifest = (staged[0] / "META-INF" / "MANIFEST.MF").read_text().replace("\n ", "")
            self.assertIn("com.acme.other", manifest)
            self.assertIn("org.eclipse.wst.wsdl", manifest)


class LaunchTemplateTest(unittest.TestCase):
    def test_java17_module_flags_and_emf_registry(self):
        from palettekit.engine_launch import default_template
        argv = default_template("mac")
        self.assertIn("--add-opens=java.base/java.lang=ALL-UNNAMED", argv)
        self.assertIn("--add-exports=java.base/sun.security.ssl=ALL-UNNAMED", argv)
        self.assertIn(
            "-Dorg.eclipse.emf.ecore.EPackage.Registry.INSTANCE="
            "com.tibco.tpcl.org.eclipse.emf.OSGiEnabledPackageRegistry", argv)
        self.assertIn("-Dorg.osgi.framework.startlevel.beginning=10", argv)


class EngineSuiteTest(unittest.TestCase):
    BWT = """<?xml version="1.0" encoding="UTF-8"?>
<emulation:EmulationData xmlns:emulation="http:///emulation.ecore" isBW="true" location="/GraphQLDemo/Tests/Test1" isSelected="true">
  <ProcessNode Id="graphqldemo.MainProcess" Name="graphqldemo.MainProcess" ModelType="BW" moduleName="GraphQLDemo" componentProcessName="ComponentMainProcess"/>
</emulation:EmulationData>
"""

    def test_parse_bwt_process_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            bwt = Path(tmp) / "Test1.bwt"
            bwt.write_text(self.BWT)
            tests = parse_bwt(bwt)
            self.assertEqual(len(tests), 1)
            test = tests[0]
            self.assertEqual(test.process_id, "graphqldemo.MainProcess")
            self.assertEqual(test.module_name, "GraphQLDemo")
            self.assertEqual(test.component_name, "ComponentMainProcess")
            self.assertEqual(test.test_case_file, "/GraphQLDemo/Tests/Test1")

    def test_suite_xml_contains_module_info_and_test_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            bwt = Path(tmp) / "Test1.bwt"
            bwt.write_text(self.BWT)
            suite = suite_from_bwt_files([bwt], module_name="GraphQLDemo",
                                         module_version="1.0.0.qualifier",
                                         app_name="GraphQLDemo.application",
                                         app_version="1.0")
            xml = suite_to_xml(suite)
            self.assertIn("<testSuiteDTO", xml)
            self.assertIn('xsi:type="testSetDTO"', xml)
            self.assertIn('xsi:type="testCaseDTO"', xml)
            self.assertIn("<packageName>graphqldemo</packageName>", xml)
            self.assertIn("<processName>graphqldemo.MainProcess</processName>", xml)
            self.assertIn("<componentName>ComponentMainProcess</componentName>", xml)
            self.assertIn("<testCaseFile>/GraphQLDemo/Tests/Test1</testCaseFile>", xml)
            self.assertIn("<moduleName>GraphQLDemo</moduleName>", xml)
            self.assertIn("<appName>GraphQLDemo.application</appName>", xml)
            self.assertIn("<showFailureDetails>true</showFailureDetails>", xml)


class EngineTestCommandTest(unittest.TestCase):
    def test_find_demo_projects(self):
        from palettekit.engine_test import find_demo_projects
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = make_project(root / "GraphQLDemo", "GraphQLDemo",
                                  "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
            application = make_project(root / "GraphQLDemo.application", "GraphQLDemo.application",
                                       "TIBCO-BW-Application: META-INF/TIBCO.xml\n")
            found_module, found_app = find_demo_projects(root)
            self.assertEqual(found_module, module.resolve())
            self.assertEqual(found_app, application.resolve())

    def test_build_demo_suite_from_bwt(self):
        from palettekit.engine_test import build_demo_suite
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = make_project(root / "GraphQLDemo", "GraphQLDemo",
                                  "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
            application = make_project(root / "GraphQLDemo.application", "GraphQLDemo.application",
                                       "TIBCO-BW-Application: META-INF/TIBCO.xml\n")
            (module / "Tests").mkdir()
            (module / "Tests" / "Test1.bwt").write_text(EngineSuiteTest.BWT)
            suite = build_demo_suite(module, application, root / "build" / "suite.xml")
            self.assertIsNotNone(suite)
            xml = suite.read_text()
            self.assertIn("<moduleName>GraphQLDemo</moduleName>", xml)
            self.assertIn("<appName>GraphQLDemo.application</appName>", xml)
            self.assertIn('xsi:type="testSetDTO"', xml)

    def test_build_demo_suite_without_bwt_returns_none(self):
        from palettekit.engine_test import build_demo_suite
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = make_project(root / "M", "M", "TIBCO-BW-ApplicationModule: x\n")
            application = make_project(root / "M.application", "M.application", "TIBCO-BW-Application: x\n")
            self.assertIsNone(build_demo_suite(module, application, root / "suite.xml"))

    def test_instructions_mention_engine_and_maven(self):
        from palettekit.engine_test import instructions
        text = instructions(Path("palette.yaml"), Path("build/suite.xml"), Path("/opt/tibco"))
        self.assertIn(f"palettekit engine --bw-home {Path('/opt/tibco')}", text)
        self.assertIn("mvn bw:bwtest", text)
        self.assertIn("Business Studio", text)


if __name__ == "__main__":
    unittest.main()


class EngineDiagnosticsTest(unittest.TestCase):
    LA = (
        "Applications:\n----\n"
        "Name        : PriceOrderDemo.application:1.0\n"
        "Bundle      : PriceOrderDemo.application_1.0.0.qualifier [495]\n"
        "State       : Deploying\n"
        "                  creating bw-application\n"
        "ConfigState : InSync\n"
        "Name        : Other.application:2.0\n"
        "State       : Running\n"
        "ConfigState : InSync\n"
    )

    def test_summarize_applications(self):
        from palettekit.engine_control import summarize_applications
        self.assertEqual(
            summarize_applications(self.LA),
            ["PriceOrderDemo.application:1.0: Deploying (creating bw-application)",
             "Other.application:2.0: Running"])

    def test_summarize_applications_empty(self):
        from palettekit.engine_control import summarize_applications
        self.assertEqual(summarize_applications("Applications:\n"), [])

    def test_fetch_osgi_returns_none_when_unreachable(self):
        from palettekit.engine_control import fetch_osgi
        with mock.patch("palettekit.engine_control.urllib.request.urlopen",
                        side_effect=OSError("refused")):
            self.assertIsNone(fetch_osgi(8090, "la"))

    def test_failure_report_names_the_stalled_application(self):
        import io
        from contextlib import redirect_stderr

        from palettekit import engine
        with mock.patch.object(engine, "fetch_osgi", return_value=self.LA), \
                redirect_stderr(io.StringIO()) as err:
            engine._print_application_states(8090)
        text = err.getvalue()
        self.assertIn("PriceOrderDemo.application:1.0: Deploying (creating bw-application)", text)
        self.assertIn("--studio-launch", text)

    def test_failure_report_when_console_is_gone(self):
        import io
        from contextlib import redirect_stderr

        from palettekit import engine
        with mock.patch.object(engine, "fetch_osgi", return_value=None), \
                redirect_stderr(io.StringIO()) as err:
            engine._print_application_states(8090)
        self.assertIn("not reachable", err.getvalue())
