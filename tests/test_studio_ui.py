"""Unit tests for the isolated Studio/SWTBot provisioning helpers.

No Business Studio, SWT display, p2 director, robocopy or Java compiler is
started: fake directory trees and patched subprocesses exercise the pure
path-rewriting, cache-cleaning, workspace-copy, JUnit-parsing and process
detection logic. The actual Studio UI suite is opt-in via
``PALETTEKIT_STUDIO_UI=1`` and skipped with a reason otherwise.
"""

from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palettekit import studio_ui

ROOT = Path(__file__).resolve().parent.parent


def fake_bw_tree(root: Path, version: str = "6.13") -> Path:
    home = root / version
    eclipse = home / "studio" / "4.0" / "eclipse"
    config = eclipse / "configuration"
    (config / "org.eclipse.equinox.simpleconfigurator").mkdir(parents=True)
    (config / "org.eclipse.osgi").mkdir(parents=True)
    (config / "config.ini").write_text(
        "eclipse.p2.data.area=file:/" + str(home).replace("\\", "/") + "/eclipse-platform/\n"
        "osgi.framework=file:../../../eclipse-platform/plugins/osgi.jar\n",
        encoding="utf-8",
    )
    (config / "org.eclipse.equinox.simpleconfigurator" / "bundles.info").write_text(
        "org.eclipse.osgi,3.18.0,plugins/org.eclipse.osgi.jar,4,false\n", encoding="utf-8"
    )
    (config / "org.eclipse.osgi" / "cache.dat").write_text("stale", encoding="utf-8")
    (config / "123.log").write_text("log", encoding="utf-8")
    (config / "config.ini").write_text(
        (config / "config.ini").read_text(encoding="utf-8")
        + "osgi.install.area=file:" + str(home).replace("\\", "/") + "\n",
        encoding="utf-8",
    )
    (eclipse / "TIBCOBusinessStudio.ini").write_text(
        "-vm\n" + str(home).replace("\\", "/") + "/tibcojre64/17/bin/server/jvm.dll\n"
        "-install\n" + str(home).replace("\\", "/") + "/studio/4.0/eclipse/\n",
        encoding="utf-8",
    )
    (eclipse / "TIBCOBusinessStudio.exe").write_text("exe", encoding="utf-8")
    (eclipse / "pid_42").write_text("42", encoding="utf-8")
    (home / "tibcojre64" / "17" / "bin").mkdir(parents=True)
    (home / "tibcojre64" / "17" / "bin" / "java.exe").write_text("java", encoding="utf-8")
    (home / "tibcojre64" / "17" / "bin" / "javac.exe").write_text("javac", encoding="utf-8")
    (home / "tibcojre64" / "17" / "bin" / "jar.exe").write_text("jar", encoding="utf-8")
    profile = (home / "eclipse-platform" / "bundlepool" / "1.0"
               / "org.eclipse.equinox.p2.engine" / "profileRegistry"
               / "TIBCOBusinessStudio-4.0.profile")
    profile.mkdir(parents=True)
    (profile / ".data").mkdir()
    (profile / ".data" / "prefs").write_text(
        "install=" + str(home) + "\n", encoding="utf-8")
    with gzip.open(profile / "1.profile.gz", "wb") as handle:
        handle.write(("org.eclipse.equinox.p2.artifact.repository|"
                      + str(home) + "/eclipse-platform").encode("utf-8"))
    (home / "eclipse-platform" / "bundlepool" / "1.0"
     / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins").mkdir(parents=True)
    return home


class RewritePathsTest(unittest.TestCase):
    def test_rewrite_copy_paths_rewrites_ini_config_data_and_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Resolve once: the fixture writes paths into files, and the
            # product resolves roots before rewriting (macOS /var is a symlink).
            root = Path(tmp).resolve()
            home = fake_bw_tree(root)
            copy_root = root / "cache" / "studio-copy"
            copy_root.mkdir(parents=True)
            # Copy the files that rewrite_copy_paths touches.
            for rel in ("studio/4.0/eclipse/TIBCOBusinessStudio.ini",
                        "studio/4.0/eclipse/configuration/config.ini"):
                src = home / rel
                dst = copy_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            profile_src = (home / "eclipse-platform" / "bundlepool" / "1.0"
                           / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                           / "TIBCOBusinessStudio-4.0.profile")
            profile_dst = (copy_root / "eclipse-platform" / "bundlepool" / "1.0"
                           / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                           / "TIBCOBusinessStudio-4.0.profile")
            (profile_dst / ".data").mkdir(parents=True)
            (profile_dst / ".data" / "prefs").write_text(
                (profile_src / ".data" / "prefs").read_text(encoding="utf-8"), encoding="utf-8")
            (profile_dst / "1.profile.gz").write_bytes((profile_src / "1.profile.gz").read_bytes())
            (profile_dst / "x.lock").write_text(str(home), encoding="utf-8")

            count = studio_ui.rewrite_copy_paths(copy_root, home)
            self.assertGreater(count, 0)
            old = str(home)
            new = str(copy_root.resolve())
            ini = (copy_root / "studio/4.0/eclipse/TIBCOBusinessStudio.ini").read_text(encoding="utf-8")
            self.assertIn(new.replace("\\", "/"), ini)
            self.assertNotIn(old.replace("\\", "/"), ini)
            cfg = (copy_root / "studio/4.0/eclipse/configuration/config.ini").read_text(
                encoding="utf-8")
            self.assertIn(new.replace("\\", "/"), cfg)
            self.assertIn("../../../eclipse-platform", cfg)
            prefs = (profile_dst / ".data" / "prefs").read_text(encoding="utf-8")
            self.assertIn(new, prefs)
            self.assertNotIn(old, prefs)
            with gzip.open(profile_dst / "1.profile.gz", "rb") as handle:
                profile_text = handle.read().decode("utf-8")
            self.assertIn(new, profile_text)
            self.assertNotIn(old, profile_text)
            # Lock files are never rewritten.
            self.assertEqual((profile_dst / "x.lock").read_text(encoding="utf-8"), old)

    def test_rewrite_copy_paths_rewrites_bw_wrappers_and_domain_configs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = fake_bw_tree(root)
            copy_root = root / "cache" / "studio-copy"
            home_path = str(home).replace("\\", "/")

            def wrapper(name: str) -> str:
                return "tibco.env.TIBCO_HOME=" + home_path + "\n"

            files = {
                "bw/6.12/bin/bwdesign.tra": wrapper("bwdesign"),
                "bw/6.12/domains/defaultdomain/appnodes/a/bwappnode-1.tra":
                    wrapper("bwappnode-1"),
                "bw/6.12/domains/defaultdomain/appnodes/a/config.ini":
                    "eclipse.home=" + home_path + "\n",
                "thor/bin/thor.tra": wrapper("thor"),
                "bw/6.12/backup/hf/bwappnode.tra": wrapper("backup"),
            }
            for rel, text in files.items():
                target = copy_root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text, encoding="utf-8")

            count = studio_ui.rewrite_copy_paths(copy_root, home)
            self.assertGreater(count, 0)
            new = str(copy_root.resolve()).replace("\\", "/")
            for rel in ("bw/6.12/bin/bwdesign.tra",
                        "bw/6.12/domains/defaultdomain/appnodes/a/bwappnode-1.tra",
                        "bw/6.12/domains/defaultdomain/appnodes/a/config.ini",
                        "thor/bin/thor.tra"):
                text = (copy_root / rel).read_text(encoding="utf-8")
                self.assertNotIn(home_path, text)
                self.assertIn(new, text)
            # Backup copies are not launch targets and stay untouched.
            backup = (copy_root / "bw/6.12/backup/hf/bwappnode.tra").read_text(encoding="utf-8")
            self.assertIn(home_path, backup)

    def test_rewrite_copy_paths_rewrites_domain_homes_properties(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            home = fake_bw_tree(root)
            copy_root = root / "cache" / "studio-copy"

            native = str(home)
            posix = native.replace("\\", "/")
            # java.util.Properties escaping: backslashes doubled, ':' as '\:'.
            native_escaped = native.replace("\\", "\\\\").replace(":", "\\:")
            posix_escaped = posix.replace(":", "\\:")
            properties = copy_root / "bw/6.12/domains/DomainHomes.properties"
            properties.parent.mkdir(parents=True)
            properties.write_text(
                "defaultdomain.domainHome=" + native_escaped + "\n"
                "defaultdomain.domainHome.escaped=" + posix_escaped + "\n"
                "defaultdomain.domainHome.posix=" + posix + "\n"
                "defaultdomain.type=local\n"
                "unrelated.setting=keep-me\n",
                encoding="utf-8",
            )

            count = studio_ui.rewrite_copy_paths(copy_root, home)
            self.assertGreater(count, 0)

            copy_native = str(copy_root.resolve())
            copy_escaped = copy_native.replace("\\", "\\\\").replace(":", "\\:")
            copy_posix = copy_native.replace("\\", "/")
            copy_posix_escaped = copy_posix.replace(":", "\\:")
            text = properties.read_text(encoding="utf-8")
            self.assertIn("defaultdomain.domainHome=" + copy_escaped, text)
            self.assertIn("defaultdomain.domainHome.escaped=" + copy_posix_escaped, text)
            self.assertIn("defaultdomain.domainHome.posix=" + copy_posix, text)
            for stale in (native_escaped, posix_escaped, posix):
                self.assertNotIn(stale, text)
            self.assertIn("defaultdomain.type=local", text)
            self.assertIn("unrelated.setting=keep-me", text)

            # Rewriting an already rewritten copy changes nothing.
            before = properties.read_text(encoding="utf-8")
            self.assertEqual(studio_ui.rewrite_copy_paths(copy_root, home), 0)
            self.assertEqual(properties.read_text(encoding="utf-8"), before)


class CopyStateTest(unittest.TestCase):
    def test_prepare_configuration_restores_bundles_info_and_removes_caches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = fake_bw_tree(root)
            copy_root = root / "cache" / "studio-copy"
            copy_root.mkdir(parents=True)
            rel = Path("studio/4.0/eclipse/configuration")
            (copy_root / rel).mkdir(parents=True)
            (copy_root / rel / "config.ini").write_text("copied", encoding="utf-8")
            (copy_root / rel / "org.eclipse.equinox.simpleconfigurator").mkdir()
            (copy_root / rel / "org.eclipse.equinox.simpleconfigurator" / "bundles.info").write_text(
                "broken\n", encoding="utf-8")
            (copy_root / rel / "org.eclipse.osgi").mkdir()
            (copy_root / rel / "org.eclipse.osgi" / "cache.dat").write_text("x", encoding="utf-8")
            (copy_root / rel / "1.log").write_text("x", encoding="utf-8")
            (copy_root / "studio/4.0/eclipse/pid_9").write_text("9", encoding="utf-8")

            studio_ui._prepare_copy_configuration(home, copy_root)
            self.assertFalse((copy_root / rel / "org.eclipse.osgi").exists())
            self.assertFalse((copy_root / rel / "1.log").exists())
            self.assertFalse((copy_root / "studio/4.0/eclipse/pid_9").exists())
            restored = (copy_root / rel / "org.eclipse.equinox.simpleconfigurator"
                        / "bundles.info").read_text(encoding="utf-8")
            self.assertIn("org.eclipse.osgi", restored)
            self.assertNotIn("broken", restored)

    def test_clean_launch_caches_keeps_bundles_info_and_p2_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = fake_bw_tree(Path(tmp) / "home")
            copy_root = Path(tmp) / "copy"
            import shutil
            shutil.copytree(home, copy_root)
            bundles = studio_ui._bundles_info(copy_root)
            profile_dir = (copy_root / "eclipse-platform" / "bundlepool" / "1.0"
                           / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                           / "TIBCOBusinessStudio-4.0.profile")
            studio_ui.clean_launch_caches(copy_root)
            self.assertTrue(bundles.is_file())
            self.assertTrue((profile_dir / "1.profile.gz").is_file())
            config = copy_root / "studio/4.0/eclipse/configuration"
            self.assertFalse((config / "org.eclipse.osgi").exists())
            self.assertFalse(list(config.glob("*.log")))
            self.assertFalse(list((copy_root / "studio/4.0/eclipse").glob("pid_*")))

    def test_source_stamp_and_marker_detects_up_to_date_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Resolve once so the stale-reference text below uses the same
            # path form as source_stamp()/is_copy_up_to_date() (macOS /var symlink).
            root = Path(tmp).resolve()
            home = fake_bw_tree(root)
            copy_root = root / "cache" / "studio-copy"
            import shutil
            shutil.copytree(home, copy_root)
            self.assertFalse(studio_ui.is_copy_up_to_date(copy_root, home))
            marker = studio_ui._marker_path(copy_root)
            marker.parent.mkdir(parents=True, exist_ok=True)
            import json
            marker.write_text(json.dumps(studio_ui.source_stamp(home)), encoding="utf-8")
            bundles = studio_ui._bundles_info(copy_root)
            bundles.write_text(bundles.read_text(encoding="utf-8")
                               + str(home) + "\n", encoding="utf-8")
            self.assertFalse(studio_ui.is_copy_up_to_date(copy_root, home))
            bundles.write_text("org.eclipse.osgi,3.18.0,plugins/osgi.jar,4,false\n",
                               encoding="utf-8")
            self.assertTrue(studio_ui.is_copy_up_to_date(copy_root, home))


class CacheKeyingTest(unittest.TestCase):
    def test_bw_version_reads_install_info(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = fake_bw_tree(Path(tmp), "6.12")
            info = home / "_installInfo"
            info.mkdir()
            (info / "BW_6.12.0_prodInfo.xml").write_text("<x/>", encoding="utf-8")
            (info / "BW_6.12.0.005_prodInfo.xml").write_text("<x/>", encoding="utf-8")
            self.assertEqual("6.12", studio_ui.bw_version(home))

    def test_bw_version_falls_back_to_directory_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = fake_bw_tree(Path(tmp), "6.13")
            self.assertEqual("6.13", studio_ui.bw_version(home))

    def test_bw_version_unknown_without_version_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = fake_bw_tree(Path(tmp), "studio")
            self.assertEqual("unknown", studio_ui.bw_version(home))

    def test_studio_copy_root_is_keyed_by_bw_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            home12 = fake_bw_tree(root / "a", "6.12")
            home13 = fake_bw_tree(root / "b", "6.13")
            self.assertEqual(cache / "6.12" / "studio-copy",
                             studio_ui.studio_copy_root(home12, cache))
            self.assertEqual(cache / "6.13" / "studio-copy",
                             studio_ui.studio_copy_root(home13, cache))

    def test_copy_marker_is_per_version_and_source_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = fake_bw_tree(root, "6.12")
            other = fake_bw_tree(root / "other", "6.12")
            copy_root = studio_ui.studio_copy_root(home, root / "cache")
            import shutil
            shutil.copytree(home, copy_root)
            marker = studio_ui._marker_path(copy_root)
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(json.dumps(studio_ui.source_stamp(home)), encoding="utf-8")
            bundles = studio_ui._bundles_info(copy_root)
            bundles.write_text("org.eclipse.osgi,3.18.0,plugins/osgi.jar,4,false\n",
                               encoding="utf-8")
            self.assertTrue(studio_ui.is_copy_up_to_date(copy_root, home))
            self.assertFalse(studio_ui.is_copy_up_to_date(copy_root, other))

    def test_write_run_info_records_install_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = fake_bw_tree(Path(tmp) / "bw", "6.12")
            info = home / "_installInfo"
            info.mkdir()
            (info / "BW_6.12.0.005_prodInfo.xml").write_text("<x/>", encoding="utf-8")
            output = Path(tmp) / "out"
            path = studio_ui.write_run_info(output, home)
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(str(home.resolve()), data["bw_home"])
            self.assertEqual("6.12", data["bw_version"])
            self.assertEqual(studio_ui.STUDIO_PRODUCT_NAME, data["studio_title"])
            self.assertEqual("4.2.1", data["swtbot_version"])
            self.assertTrue(data["date"])


class RegisterPluginTest(unittest.TestCase):
    def test_register_plugin_copies_jar_and_replaces_bundles_info_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_root = fake_bw_tree(root)
            source = root / "src" / "META-INF" / "MANIFEST.MF"
            source.parent.mkdir(parents=True)
            source.write_text(
                "Manifest-Version: 1.0\nBundle-SymbolicName: com.example.test;singleton:=true\n"
                "Bundle-Version: 1.2.3\n", encoding="utf-8")
            jar = root / "test.jar"
            jar.write_bytes(b"jar")
            first = studio_ui.register_plugin(copy_root, jar, source)
            second = studio_ui.register_plugin(copy_root, jar, source)
            self.assertEqual(first, second)
            self.assertTrue(first.is_file())
            text = studio_ui._bundles_info(copy_root).read_text(encoding="utf-8")
            self.assertEqual(text.count("com.example.test,1.2.3,"), 1)
            self.assertIn("plugins/com.example.test_1.2.3.jar", text)

    def test_swtbot_installed_requires_plugins_and_bundles_info(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = fake_bw_tree(Path(tmp))
            eclipse = studio_ui._studio_launcher(copy_root).parent
            plugins = eclipse / "plugins"
            plugins.mkdir()
            (plugins / "org.eclipse.swtbot.eclipse.finder_4.2.1.jar").write_text("", encoding="utf-8")
            (plugins / "org.eclipse.swtbot.eclipse.junit.headless_4.2.1.jar").write_text(
                "", encoding="utf-8")
            self.assertFalse(studio_ui.swtbot_installed(copy_root))
            bundles = studio_ui._bundles_info(copy_root)
            bundles.write_text(
                bundles.read_text(encoding="utf-8")
                + "org.eclipse.swtbot.eclipse.finder,4.2.1,plugins/finder.jar,4,false\n"
                + "org.eclipse.swtbot.eclipse.junit.headless,4.2.1,plugins/headless.jar,4,false\n",
                encoding="utf-8",
            )
            self.assertTrue(studio_ui.swtbot_installed(copy_root))


class WorkspaceTest(unittest.TestCase):
    def test_prepare_workspace_copies_only_requested_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit = root / "kit"
            for name in ("App", "App.application", "Other"):
                project = kit / name
                project.mkdir(parents=True)
                (project / ".project").write_text(f"<project>{name}</project>", encoding="utf-8")
                (project / "file.txt").write_text(f"original-{name}", encoding="utf-8")
            run_dir = root / "run"
            workspace, projects_dir = studio_ui.prepare_workspace(
                run_dir, kit, ["App", "App.application"])
            self.assertTrue(workspace.is_dir())
            self.assertTrue((projects_dir / "App" / ".project").is_file())
            self.assertTrue((projects_dir / "App.application" / ".project").is_file())
            self.assertFalse((projects_dir / "Other").exists())
            (projects_dir / "App" / "file.txt").write_text("changed", encoding="utf-8")
            self.assertEqual((kit / "App" / "file.txt").read_text(encoding="utf-8"), "original-App")

    def test_prepare_workspace_requires_project_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit = Path(tmp) / "kit"
            (kit / "Missing").mkdir(parents=True)
            with self.assertRaises(RuntimeError):
                studio_ui.prepare_workspace(Path(tmp) / "run", kit, ["Missing"])


class JunitParseTest(unittest.TestCase):
    def test_parse_junit_reports_cases_and_timings(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "junit.xml"
            xml.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<testsuite name="T" tests="2" failures="1" errors="0" time="3.5">\n'
                '  <testcase classname="a.B" name="ok" time="1.25"/>\n'
                '  <testcase classname="a.B" name="bad" time="2.25">'
                '<failure message="boom">trace</failure></testcase>\n'
                '</testsuite>\n', encoding="utf-8")
            summary = studio_ui.parse_junit(xml)
            self.assertIsNotNone(summary)
            assert summary is not None
            self.assertEqual((summary.tests, summary.failures, summary.errors),
                             (2, 1, 0))
            self.assertEqual([c.name for c in summary.cases], ["ok", "bad"])
            self.assertEqual([c.status for c in summary.cases], ["passed", "failed"])
            self.assertIn("boom", summary.cases[1].message)
            text = studio_ui.format_summary(summary)
            self.assertIn("tests=2 failures=1 errors=0", text)
            self.assertIn("a.B.bad: 2.250s [failed]", text)

    def test_parse_junit_handles_missing_or_invalid_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.xml"
            self.assertIsNone(studio_ui.parse_junit(missing))
            broken = Path(tmp) / "broken.xml"
            broken.write_text("not xml", encoding="utf-8")
            self.assertIsNone(studio_ui.parse_junit(broken))


class ProcessDetectionTest(unittest.TestCase):
    LISTING = (
        '"TIBCOBusinessStudio.exe","4242","Console","1","100 K"\n'
        '"java.exe","111","Console","1","10 K"\n'
        '"bwdesign.exe","77","Console","1","20 K"\n'
    )

    def test_parse_tasklist_filters_known_images(self):
        self.assertEqual(
            [("TIBCOBusinessStudio.exe", "4242"), ("bwdesign.exe", "77")],
            studio_ui.parse_tasklist(self.LISTING),
        )

    def test_parse_tasklist_handles_empty_and_malformed_rows(self):
        self.assertEqual([], studio_ui.parse_tasklist(""))
        self.assertEqual([], studio_ui.parse_tasklist("not,enough\n\n"))

    def test_running_studio_processes_returns_empty_off_windows(self):
        with mock.patch.object(studio_ui.os, "name", "posix"):
            self.assertEqual([], studio_ui.running_studio_processes())

    def test_ensure_no_studio_running_refuses_when_one_is_running(self):
        with mock.patch.object(studio_ui, "running_studio_processes",
                               return_value=[("bwdesign.exe", "77")]), \
                self.assertRaises(RuntimeError) as ctx:
            studio_ui.ensure_no_studio_running()
        self.assertIn("bwdesign.exe", str(ctx.exception))

    def test_ensure_no_studio_running_accepts_clean_machine(self):
        with mock.patch.object(studio_ui, "running_studio_processes", return_value=[]):
            studio_ui.ensure_no_studio_running()


class OptInStudioUiTest(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("PALETTEKIT_STUDIO_UI") == "1" and os.name == "nt",
        "Studio UI SWTBot tests need an interactive Windows desktop and a real "
        "Business Studio install; set PALETTEKIT_STUDIO_UI=1 "
        "(plus BW_HOME / --bw-home and PALETTEKIT_KIT_DIR) to run them, "
        "or run tools/qa-studio-ui-windows/run.py directly",
    )
    def test_studio_ui_suite(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "qa-studio-ui-windows" / "run.py")],
            cwd=str(ROOT), check=False,
        )
        self.assertEqual(0, result.returncode)


if __name__ == "__main__":
    unittest.main()
