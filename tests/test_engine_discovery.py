"""Unit tests for palettekit.engine_discovery (fake trees, no BW install needed)."""

import argparse
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palettekit import engine_discovery as ed
from palettekit.errors import EngineConfigurationError


def _write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _mkdir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


class DetectOsTest(unittest.TestCase):
    def system(self, value: str) -> str:
        with mock.patch.object(ed.platform, "system", return_value=value):
            return ed.detect_os()

    def test_windows(self):
        self.assertEqual(self.system("Windows"), "win")

    def test_darwin_and_mac(self):
        self.assertEqual(self.system("Darwin"), "mac")
        self.assertEqual(self.system("macOS"), "mac")

    def test_anything_else_is_unix(self):
        self.assertEqual(self.system("Linux"), "unix")
        self.assertEqual(self.system(""), "unix")
        self.assertEqual(self.system("FreeBSD"), "unix")


class DiscoverLauncherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "tibco"
        self.home.mkdir()

    def test_primary_eclipse_platform_jar_newest_wins(self):
        plugins = (self.home / "bw/6.13/eclipse-platform/bundlepool/1.0/"
                   "org.eclipse.equinox.p2.touchpoint.eclipse/plugins")
        _write(plugins / "org.eclipse.equinox.launcher_1.5.0.jar")
        newest = _write(plugins / "org.eclipse.equinox.launcher_1.6.0.jar")
        _write(plugins / "unrelated.jar")
        self.assertEqual(ed.discover_launcher(self.home, "bw/6.13"), newest)

    def test_p2director_location_is_used_when_eclipse_platform_is_absent(self):
        plugins = self.home / "bw/6.13/tools/p2director/eclipse/plugins"
        jar = _write(plugins / "org.eclipse.equinox.launcher_1.4.0.jar")
        self.assertEqual(ed.discover_launcher(self.home, "bw/6.13"), jar)

    def test_leading_slash_in_bw_home_is_stripped(self):
        plugins = self.home / "bw/6.13/tools/p2director/eclipse/plugins"
        jar = _write(plugins / "org.eclipse.equinox.launcher_1.4.0.jar")
        self.assertEqual(ed.discover_launcher(self.home, "/bw/6.13"), jar)

    def test_without_bw_home_only_tibco_home_is_searched_first_phase(self):
        plugins = self.home / "tools/p2director/eclipse/plugins"
        jar = _write(plugins / "org.eclipse.equinox.launcher_1.4.0.jar")
        self.assertEqual(ed.discover_launcher(self.home), jar)
        self.assertEqual(ed.discover_launcher(self.home, ""), jar)

    def test_parent_of_bw_home_is_a_primary_root(self):
        # bw/6.13/eclipse-platform/... is absent, but bw/eclipse-platform/... exists
        plugins = (self.home / "bw/eclipse-platform/bundlepool/1.0/"
                   "org.eclipse.equinox.p2.touchpoint.eclipse/plugins")
        jar = _write(plugins / "org.eclipse.equinox.launcher_1.2.0.jar")
        self.assertEqual(ed.discover_launcher(self.home, "bw/6.13"), jar)

    def test_fallback_glob_finds_a_jar_elsewhere_and_picks_the_last(self):
        _write(self.home / "deep/a/org.eclipse.equinox.launcher_1.0.0.jar")
        newest = _write(self.home / "deep/b/org.eclipse.equinox.launcher_2.0.0.jar")
        self.assertEqual(ed.discover_launcher(self.home, "bw/6.13"), newest)

    def test_empty_primary_dir_falls_through_to_the_glob_search(self):
        _mkdir(self.home / "eclipse-platform/bundlepool/1.0/"
               "org.eclipse.equinox.p2.touchpoint.eclipse/plugins")
        jar = _write(self.home / "elsewhere/org.eclipse.equinox.launcher_9.9.9.jar")
        self.assertEqual(ed.discover_launcher(self.home), jar)

    def test_no_launcher_anywhere_returns_none(self):
        self.assertIsNone(ed.discover_launcher(self.home, "bw/6.13"))
        self.assertIsNone(ed.discover_launcher(self.home / "missing", "bw/6.13"))


class DiscoverOsgiFrameworkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "tibco"
        self.bw = self.home / "bw/6.13"

    def test_system_lib_common_newest_jar_wins(self):
        common = self.bw / "system/lib/common"
        _write(common / "org.eclipse.osgi_3.18.0.jar")
        newest = _write(common / "org.eclipse.osgi_3.19.0.jar")
        self.assertEqual(ed.discover_osgi_framework(self.home, "bw/6.13"), newest)

    def test_hotfix_location_is_used_when_primary_is_empty(self):
        _mkdir(self.bw / "system/lib/common")
        hotfix = self.bw / "system/hotfix/lib/common"
        jar = _write(hotfix / "org.eclipse.osgi_3.19.1.jar")
        self.assertEqual(ed.discover_osgi_framework(self.home, "bw/6.13"), jar)

    def test_fallback_glob_under_bw_home(self):
        jar = _write(self.bw / "somewhere/deep/org.eclipse.osgi_3.17.0.jar")
        self.assertEqual(ed.discover_osgi_framework(self.home, "bw/6.13"), jar)

    def test_no_osgi_jar_returns_none(self):
        _mkdir(self.bw / "system/lib/common")
        self.assertIsNone(ed.discover_osgi_framework(self.home, "bw/6.13"))
        self.assertIsNone(ed.discover_osgi_framework(self.home / "missing", "bw/6.13"))

    def test_empty_bw_home_means_tibco_home_is_the_bw_root(self):
        jar = _write(self.home / "system/lib/common/org.eclipse.osgi_3.18.0.jar")
        self.assertEqual(ed.discover_osgi_framework(self.home, ""), jar)


class DiscoverJavaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "tibco"
        self.home.mkdir()

    def test_windows_java17_under_tibco_home(self):
        java = _write(self.home / "tibcojre64/17/bin/java.exe")
        self.assertEqual(ed.discover_java(self.home, "win"), java)

    def test_windows_falls_back_to_java11(self):
        java = _write(self.home / "tibcojre64/11/bin/java.exe")
        self.assertEqual(ed.discover_java(self.home, "win"), java)

    def test_mac_contents_home_layout(self):
        java = _write(self.home / "tibcojre64/17/Contents/Home/bin/java")
        self.assertEqual(ed.discover_java(self.home, "mac"), java)

    def test_unix_layout_for_any_other_os_name(self):
        java = _write(self.home / "tibcojre64/17/bin/java")
        self.assertEqual(ed.discover_java(self.home, "unix"), java)
        self.assertEqual(ed.discover_java(self.home, "linux"), java)

    def test_bw_home_root_is_checked_before_tibco_home(self):
        bw_java = _write(self.home / "bw/6.13/tibcojre64/17/bin/java.exe")
        _write(self.home / "tibcojre64/17/bin/java.exe")
        self.assertEqual(ed.discover_java(self.home, "win", "bw/6.13"), bw_java)

    def test_parent_of_bw_home_is_a_root(self):
        java = _write(self.home / "tibcojre64/17/bin/java.exe")
        self.assertEqual(ed.discover_java(self.home, "win", "bw/6.13"), java)

    def test_path_fallback_when_no_bundled_jre_exists(self):
        with mock.patch("shutil.which", return_value="/fake/bin/java"):
            found = ed.discover_java(self.home, "win", "bw/6.13")
        self.assertEqual(found, Path("/fake/bin/java"))

    def test_no_jre_and_no_java_on_path_returns_none(self):
        with mock.patch("shutil.which", return_value=None):
            self.assertIsNone(ed.discover_java(self.home, "win"))


class FindStudioSourcesTest(unittest.TestCase):
    def test_all_sources_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            (ws / ".com.tibco.bw.rad").mkdir()
            launch = _write(ws / ".com.tibco.bw.rad/BWApplication.launch", "<launch/>")
            runtime = _write(ws / ".com.tibco.bw.rad/runtime.target", "<target/>")
            config = _write(ws / ".metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini")
            found = ed.find_studio_sources(ws)
            self.assertEqual(found, {"launch": launch, "config": config, "runtime_target": runtime})

    def test_missing_workspace_means_all_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            found = ed.find_studio_sources(Path(tmp) / "nope")
            self.assertEqual(found, {"launch": None, "config": None, "runtime_target": None})

    def test_partial_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            config = _write(ws / ".metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini")
            found = ed.find_studio_sources(Path(tmp))
            self.assertEqual(found["config"], config)
            self.assertIsNone(found["launch"])
            self.assertIsNone(found["runtime_target"])


class FindAppnodeConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bw = Path(self.tmp.name) / "bw"

    def appnode(self, domain: str, app: str, node: str) -> Path:
        return _write(self.bw / f"domains/{domain}/appspaces/{app}/appnodes/{node}/config.ini")

    def test_no_config_returns_none(self):
        self.assertIsNone(ed.find_appnode_config(self.bw))
        self.assertIsNone(ed.find_appnode_config(self.bw / "missing"))

    def test_single_config(self):
        cfg = self.appnode("mydomain", "myappspace", "mynode")
        self.assertEqual(ed.find_appnode_config(self.bw), cfg)

    def test_default_appnode_is_preferred_over_sorted_first(self):
        self.appnode("aaa-domain", "aaa-space", "aaa-node")
        default = self.appnode("defaultdomain", "defaultappspace", "defaultappnode")
        self.assertEqual(ed.find_appnode_config(self.bw), default)

    def test_without_a_default_the_sorted_first_wins(self):
        first = self.appnode("aaa-domain", "space", "node")
        self.appnode("zzz-domain", "space", "node")
        self.assertEqual(ed.find_appnode_config(self.bw), first)

    def test_partially_default_names_do_not_count_as_default(self):
        first = self.appnode("aaa-domain", "space", "node")
        self.appnode("defaultdomain", "space", "node")
        self.assertEqual(ed.find_appnode_config(self.bw), first)


class DiscoverBwProjectsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ws = Path(self.tmp.name) / "ws"
        self.ws.mkdir()

    def manifest_project(self, name: str, text: str) -> Path:
        project = self.ws / name
        _write(project / "META-INF/MANIFEST.MF", text)
        return project.resolve()

    def dot_project(self, name: str, text: str) -> Path:
        project = self.ws / name
        _write(project / ".project", text)
        return project.resolve()

    def test_missing_workspace_returns_empty_list(self):
        self.assertEqual(ed.discover_bw_projects(self.ws / "missing"), [])

    def test_empty_workspace_returns_empty_list(self):
        _write(self.ws / "plain.txt", "not a project")
        self.assertEqual(ed.discover_bw_projects(self.ws), [])

    def test_project_detected_by_tibco_bw_manifest_header(self):
        project = self.manifest_project("Module", "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project])

    def test_project_detected_by_com_tibco_bw_manifest_content(self):
        project = self.manifest_project("Module", "Bundle-Name: com.tibco.bw.core.model\n")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project])

    def test_project_detected_by_dot_project_bw_nature(self):
        project = self.dot_project("Module", "<nature>com.tibco.bw.module</nature>")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project])

    def test_project_detected_by_dot_project_zion_nature(self):
        project = self.dot_project("Module", "<nature>com.tibco.zion.core</nature>")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project])

    def test_non_bw_project_is_ignored(self):
        self.manifest_project("PlainJava", "Bundle-SymbolicName: plain\n")
        self.dot_project("PlainJava2", "<nature>org.eclipse.jdt.core.javanature</nature>")
        self.assertEqual(ed.discover_bw_projects(self.ws), [])

    def test_workspace_itself_can_be_a_project(self):
        _write(self.ws / "META-INF/MANIFEST.MF", "TIBCO-BW-Application: x\n")
        self.assertEqual(ed.discover_bw_projects(self.ws), [self.ws.resolve()])

    def test_results_are_sorted_by_project_name(self):
        zeta = self.manifest_project("Zeta", "TIBCO-BW-ApplicationModule: x\n")
        alpha = self.dot_project("Alpha", "com.tibco.bw.x")
        mid = self.manifest_project("Mid", "com.tibco.bw.y")
        self.assertEqual(ed.discover_bw_projects(self.ws), [alpha, mid, zeta])

    def test_unreadable_manifest_directory_is_skipped_without_crashing(self):
        project = self.ws / "Broken"
        (project / "META-INF/MANIFEST.MF").mkdir(parents=True)
        self.assertEqual(ed.discover_bw_projects(self.ws), [])

    def test_unreadable_manifest_falls_through_to_dot_project(self):
        project = self.ws / "Broken"
        (project / "META-INF/MANIFEST.MF").mkdir(parents=True)
        _write(project / ".project", "com.tibco.bw.nature")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project.resolve()])

    def test_unreadable_dot_project_directory_is_skipped(self):
        project = self.ws / "Broken"
        (project / ".project").mkdir(parents=True)
        _write(project / "META-INF/MANIFEST.MF", "Bundle-SymbolicName: plain\n")
        self.assertEqual(ed.discover_bw_projects(self.ws), [])

    def test_plain_manifest_with_bw_dot_project_is_included_once(self):
        project = self.ws / "Module"
        _write(project / "META-INF/MANIFEST.MF", "Bundle-SymbolicName: plain\n")
        _write(project / ".project", "com.tibco.zion.x")
        self.assertEqual(ed.discover_bw_projects(self.ws), [project.resolve()])


class SelectSourceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bw_home = self.root / "bw"
        self.ws = self.root / "ws"
        self.ws.mkdir()

    def add_appnode(self) -> Path:
        return _write(self.bw_home / "domains/defaultdomain/appspaces/defaultappspace/"
                      "appnodes/defaultappnode/config.ini")

    def add_studio_config(self) -> Path:
        return _write(self.ws / ".metadata/.plugins/org.eclipse.pde.core/BWApplication/config.ini")

    def args(self, **values) -> argparse.Namespace:
        base = {"source": "auto", "workspace": None, "project_dir": None}
        base.update(values)
        return argparse.Namespace(**base)

    def test_explicit_studio_with_workspace(self):
        config = self.add_studio_config()
        kind, sources = ed.select_source(self.args(source="studio", workspace=str(self.ws)), self.bw_home)
        self.assertEqual(kind, "studio")
        self.assertEqual(sources["config"], config.resolve())

    def test_explicit_studio_without_workspace_raises(self):
        with self.assertRaises(EngineConfigurationError) as ctx:
            ed.select_source(self.args(source="studio"), self.bw_home)
        self.assertEqual(str(ctx.exception), "--workspace is required for --source studio")

    def test_explicit_studio_with_empty_workspace_raises(self):
        with self.assertRaises(EngineConfigurationError):
            ed.select_source(self.args(source="studio", workspace=""), self.bw_home)

    def test_explicit_appnode(self):
        appnode = self.add_appnode()
        kind, sources = ed.select_source(self.args(source="appnode"), self.bw_home)
        self.assertEqual((kind, sources), ("appnode", {"config": appnode}))

    def test_explicit_appnode_without_config_raises(self):
        with self.assertRaises(EngineConfigurationError) as ctx:
            ed.select_source(self.args(source="appnode"), self.bw_home)
        self.assertEqual(str(ctx.exception), "no AppNode config.ini found under BW home")

    def test_explicit_maven_prefers_workspace_over_project_dir(self):
        kind, sources = ed.select_source(
            self.args(source="maven", workspace=str(self.ws), project_dir=str(self.root / "elsewhere")),
            self.bw_home)
        self.assertEqual((kind, sources), ("maven", {"maven_root": str(self.ws.resolve())}))

    def test_explicit_maven_uses_project_dir_without_workspace(self):
        project = self.root / "proj"
        project.mkdir()
        kind, sources = ed.select_source(self.args(source="maven", project_dir=str(project)), self.bw_home)
        self.assertEqual((kind, sources), ("maven", {"maven_root": str(project.resolve())}))

    def test_explicit_maven_without_anything_uses_current_directory(self):
        kind, sources = ed.select_source(argparse.Namespace(source="maven"), self.bw_home)
        self.assertEqual((kind, sources), ("maven", {"maven_root": str(Path(".").resolve())}))

    def test_explicit_scan_returns_empty_sources(self):
        self.add_appnode()
        self.assertEqual(ed.select_source(self.args(source="scan"), self.bw_home), ("scan", {}))

    def test_auto_prefers_studio_config_over_appnode(self):
        self.add_appnode()
        self.add_studio_config()
        kind, _sources = ed.select_source(self.args(workspace=str(self.ws)), self.bw_home)
        self.assertEqual(kind, "studio")

    def test_auto_appnode_beats_maven_pom(self):
        appnode = self.add_appnode()
        _write(self.ws / "pom.xml", "<project/>")
        kind, sources = ed.select_source(self.args(workspace=str(self.ws)), self.bw_home)
        self.assertEqual((kind, sources), ("appnode", {"config": appnode}))

    def test_auto_maven_when_pom_exists_in_workspace(self):
        _write(self.ws / "pom.xml", "<project/>")
        kind, sources = ed.select_source(self.args(workspace=str(self.ws)), self.bw_home)
        self.assertEqual((kind, sources), ("maven", {"maven_root": str(self.ws.resolve())}))

    def test_auto_maven_when_pom_exists_in_project_dir_without_workspace(self):
        project = self.root / "proj"
        _write(project / "pom.xml", "<project/>")
        kind, sources = ed.select_source(self.args(project_dir=str(project)), self.bw_home)
        self.assertEqual((kind, sources), ("maven", {"maven_root": str(project.resolve())}))

    def test_auto_runtime_target_without_config_falls_to_scan_with_studio_dict(self):
        runtime = _write(self.ws / ".com.tibco.bw.rad/runtime.target", "<target/>")
        kind, sources = ed.select_source(self.args(workspace=str(self.ws)), self.bw_home)
        self.assertEqual(kind, "scan")
        self.assertEqual(sources["runtime_target"], runtime.resolve())
        self.assertIsNone(sources["config"])

    def test_auto_with_nothing_is_plain_scan(self):
        self.assertEqual(ed.select_source(self.args(workspace=str(self.ws)), self.bw_home), ("scan", {}))
        self.assertEqual(ed.select_source(self.args(), self.bw_home), ("scan", {}))

    def test_unknown_source_falls_through_to_auto(self):
        appnode = self.add_appnode()
        kind, sources = ed.select_source(self.args(source="bogus"), self.bw_home)
        self.assertEqual((kind, sources), ("appnode", {"config": appnode}))

    def test_none_source_means_auto(self):
        kind, _sources = ed.select_source(self.args(source=None, workspace=str(self.ws)), self.bw_home)
        self.assertEqual(kind, "scan")

    def test_missing_source_attribute_means_auto(self):
        kind, sources = ed.select_source(argparse.Namespace(workspace=str(self.ws)), self.bw_home)
        self.assertEqual((kind, sources), ("scan", {}))


class AutoDetectTibcoHomeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def fake_home(self, *parts: str):
        home = self.root.joinpath(*parts) if parts else self.root
        return mock.patch.object(Path, "home", classmethod(lambda cls, h=home: h))

    def test_explicit_value_wins_over_env(self):
        with mock.patch.dict(os.environ, {"TIBCO_HOME": "/from/env"}, clear=True):
            self.assertEqual(ed.auto_detect_tibco_home("/explicit"), "/explicit")

    def test_env_value_is_used_when_nothing_explicit(self):
        with mock.patch.dict(os.environ, {"TIBCO_HOME": "/from/env"}, clear=True):
            self.assertEqual(ed.auto_detect_tibco_home(), "/from/env")
            self.assertEqual(ed.auto_detect_tibco_home(""), "/from/env")

    def test_home_tibco_home_is_found_without_env(self):
        home = self.root / "home"
        expected = home / "tibco_home"
        expected.mkdir(parents=True)
        with mock.patch.dict(os.environ, {}, clear=True), self.fake_home("home"):
            self.assertEqual(ed.auto_detect_tibco_home(), str(expected))

    def exists_only_for(self, accepted_suffix: str):
        original = Path.exists

        def fake_exists(path_self):
            text = str(path_self).replace("\\", "/")
            if text.endswith(("/tibco_home", "/opt/tibco", "/Applications/tibco")):
                return text.endswith(accepted_suffix)
            return original(path_self)

        return mock.patch.object(Path, "exists", fake_exists)

    def test_opt_tibco_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.fake_home("home"), \
                self.exists_only_for("/opt/tibco"):
            self.assertEqual(ed.auto_detect_tibco_home(), str(Path("/opt/tibco")))

    def test_applications_tibco_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.fake_home("home"), \
                self.exists_only_for("/Applications/tibco"):
            self.assertEqual(ed.auto_detect_tibco_home(), str(Path("/Applications/tibco")))

    def test_nothing_found_returns_empty_string(self):
        with mock.patch.dict(os.environ, {}, clear=True), self.fake_home("home"), \
                self.exists_only_for("/never-matches"):
            self.assertEqual(ed.auto_detect_tibco_home(), "")


class AutoDetectBwHomeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name) / "tibco"
        self.home.mkdir()

    def bw_with_system(self, *parts: str) -> Path:
        path = self.home.joinpath(*parts)
        (path / "system/lib/common").mkdir(parents=True)
        return path

    def test_explicit_existing_path_is_returned_unchanged(self):
        _mkdir(self.home / "bw/6.13")
        self.assertEqual(ed.auto_detect_bw_home(str(self.home), "bw/6.13"), "bw/6.13")
        self.assertEqual(ed.auto_detect_bw_home(str(self.home), "/bw/6.13"), "/bw/6.13")

    def test_explicit_without_tibco_home_is_returned_as_is(self):
        self.assertEqual(ed.auto_detect_bw_home("", "bw/6.13"), "bw/6.13")

    def test_explicit_missing_falls_through_to_detected_candidate(self):
        self.bw_with_system("bw/6.12")
        found = ed.auto_detect_bw_home(str(self.home), "bw/9.99")
        self.assertEqual(found, str(Path("bw/6.12")))

    def test_explicit_missing_and_no_candidate_returns_the_explicit_value(self):
        self.assertEqual(ed.auto_detect_bw_home(str(self.home), "bw/9.99"), "bw/9.99")

    def test_no_tibco_home_and_no_explicit_returns_empty(self):
        self.assertEqual(ed.auto_detect_bw_home(""), "")
        self.assertEqual(ed.auto_detect_bw_home("", ""), "")

    def test_detects_lexicographically_last_bw_with_system_layout(self):
        self.bw_with_system("bw/6.12")
        self.bw_with_system("bw/6.13")
        self.assertEqual(ed.auto_detect_bw_home(str(self.home)), str(Path("bw/6.13")))

    def test_detects_bw6_nested_layout(self):
        self.bw_with_system("bw6/6.13/bw/6.13")
        found = ed.auto_detect_bw_home(str(self.home))
        self.assertEqual(found, str(Path("bw6/6.13/bw/6.13")))

    def test_detects_bwce_layout(self):
        self.bw_with_system("bwce/6.0")
        self.assertEqual(ed.auto_detect_bw_home(str(self.home)), str(Path("bwce/6.0")))

    def test_relative_to_failure_returns_absolute_path_for_system_layout(self):
        best = self.bw_with_system("bw/6.13")

        def no_relative(path_self, *args):
            raise ValueError("not relative")

        with mock.patch.object(Path, "relative_to", no_relative):
            self.assertEqual(ed.auto_detect_bw_home(str(self.home)), str(best))

    def test_fallback_old_layout_without_system_lib_common(self):
        _mkdir(self.home / "bw6/6.13/bw")
        found = ed.auto_detect_bw_home(str(self.home))
        self.assertEqual(found, str(Path("bw6/6.13/bw")))

    def test_fallback_relative_to_failure_returns_absolute_path(self):
        best = _mkdir(self.home / "bw6/6.13/bw")

        def no_relative(path_self, *args):
            raise ValueError("not relative")

        with mock.patch.object(Path, "relative_to", no_relative):
            self.assertEqual(ed.auto_detect_bw_home(str(self.home)), str(best))

    def test_no_candidate_returns_empty_string(self):
        self.assertEqual(ed.auto_detect_bw_home(str(self.home)), "")


class CollectModuleDirsTest(unittest.TestCase):
    def test_only_existing_directories_are_kept_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "a"
            second = root / "b"
            first.mkdir()
            second.mkdir()
            a_file = _write(root / "file.txt")
            found = ed.collect_module_dirs([str(second), str(a_file), str(root / "missing"), str(first)])
            self.assertEqual(found, [second.resolve(), first.resolve()])

    def test_empty_input_returns_empty_list(self):
        self.assertEqual(ed.collect_module_dirs([]), [])


class IsJavaProjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name) / "p"
        self.project.mkdir()

    def test_missing_dot_project_is_not_java(self):
        self.assertFalse(ed._is_java_project(self.project))

    def test_java_nature(self):
        _write(self.project / ".project",
               "<projectDescription><natures><nature>org.eclipse.jdt.core.javanature</nature>"
               "</natures></projectDescription>")
        self.assertTrue(ed._is_java_project(self.project))

    def test_java_nature_with_surrounding_whitespace(self):
        _write(self.project / ".project",
               "<projectDescription><natures><nature>\n  org.eclipse.jdt.core.javanature \n"
               "</nature></natures></projectDescription>")
        self.assertTrue(ed._is_java_project(self.project))

    def test_non_java_natures(self):
        _write(self.project / ".project",
               "<projectDescription><natures><nature>com.tibco.bw.module</nature>"
               "</natures></projectDescription>")
        self.assertFalse(ed._is_java_project(self.project))

    def test_malformed_xml_is_not_java(self):
        _write(self.project / ".project", "<projectDescription><natures><nature>oops")
        self.assertFalse(ed._is_java_project(self.project))

    def test_dot_project_as_directory_is_not_java(self):
        (self.project / ".project").mkdir()
        self.assertFalse(ed._is_java_project(self.project))

    def test_empty_nature_text_is_not_java(self):
        _write(self.project / ".project",
               "<projectDescription><natures><nature/></natures></projectDescription>")
        self.assertFalse(ed._is_java_project(self.project))


if __name__ == "__main__":
    unittest.main()
