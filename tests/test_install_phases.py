"""Characterization tests for install/repair branches not covered before.

Covers the stale-.bak cleanup and tmp-replace rollback in the copy phase,
rollback OSError swallowing, the dest-is-None preflight guard, the
no-restore-attempt case in a failed Studio install, _p2_ius fallbacks,
and repair branches for partial filesystem damage, report read errors,
expected-IU fallback, p2 reinstall outcomes and hint precedence.
"""

import gzip
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit import install as installmod
from palettekit.descriptor import load

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo-tools" / "palette.yaml"

CONTENT_XML = (
    "<repository>"
    "<unit id='com.acme.bw.demotools.palette.demotools.design.feature.feature.group' version='1.0.0'>"
    "</unit>"
    "<unit id='com.acme.bw.demotools.palette.demotools.model.feature.feature.group' version='1.0.0'>"
    "</unit>"
    "</repository>"
)
DESIGN_IU = "com.acme.bw.demotools.palette.demotools.design.feature.feature.group"
MODEL_IU = "com.acme.bw.demotools.palette.demotools.model.feature.feature.group"
VERSIONED_IUS = f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0"
FALLBACK_IUS = (
    "com.acme.bw.demotools.palette.demotools.design.feature.priceorder.feature.group,"
    f"{MODEL_IU}")


def fake_bw_home(root: Path, java: bool = True) -> Path:
    home = root / "tibco"
    (home / "bw" / "6.12" / "system").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    bindir = home / "tibcojre64" / "17" / "bin"
    bindir.mkdir(parents=True)
    if java:
        (bindir / "java").write_text("")
        (bindir / "javac").write_text("")
    plugins = home / "tools" / "p2director" / "eclipse" / "plugins"
    plugins.mkdir(parents=True)
    (plugins / "org.eclipse.equinox.launcher_1.2.3.jar").write_text("")
    registry = (home / "eclipse-platform" / "bundlepool" / "1.0"
                / "org.eclipse.equinox.p2.engine" / "profileRegistry")
    (registry / "TIBCOBusinessStudio-4.0.profile").mkdir(parents=True)
    touch = (home / "eclipse-platform" / "bundlepool" / "1.0"
             / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
    touch.mkdir(parents=True)
    return home


def write_profile(home: Path, text: str) -> None:
    directory = (home / "eclipse-platform" / "bundlepool" / "1.0"
                 / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                 / "TIBCOBusinessStudio-4.0.profile")
    directory.mkdir(parents=True, exist_ok=True)
    with gzip.open(directory / "1.profile.gz", "wt") as fh:
        fh.write(text)


def make_out(root: Path, descriptor, marker: str = "v1") -> Path:
    out = root / "out"
    src = out / "dist" / "palette" / descriptor.palette.version
    (src / "lib").mkdir(parents=True)
    (src / "lib" / "bwextension.ini").write_text(marker)
    (src / "runtime").mkdir()
    (src / "p2repos").mkdir()
    (src / "p2repos" / "content.xml").write_text(CONTENT_XML)
    return out


def palette_dst(home: Path, descriptor) -> Path:
    return (home / "bw" / "palettes" / descriptor.palette.name.lower()
            / descriptor.palette.version)


def link_path(home: Path, descriptor) -> Path:
    return (home / "bw" / "6.12" / "ext" / "palettes"
            / f"{descriptor.palette.package}.{descriptor.palette.name.lower()}.link")


def read_report(home: Path, descriptor):
    return json.loads(installmod._install_report_path(descriptor, home).read_text())


class P2IUsFallbackBranchTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def test_unversioned_with_no_bw_home_returns_all_units(self):
        with tempfile.TemporaryDirectory() as td:
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(CONTENT_XML)
            self.assertEqual(
                installmod._p2_ius(self.descriptor, None, False, palette_dir),
                f"{DESIGN_IU},{MODEL_IU}")

    def test_missing_content_file_falls_back_to_synthetic_names(self):
        with tempfile.TemporaryDirectory() as td:
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            self.assertEqual(
                installmod._p2_ius(self.descriptor, None, True, palette_dir), FALLBACK_IUS)

    def test_missing_installed_content_file_falls_back_via_bw_home(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            self.assertEqual(installmod._p2_ius(self.descriptor, home, True), FALLBACK_IUS)


class InstallCopyPhaseTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def install_no_studio(self, home, out):
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)

    def test_stale_backup_is_removed_before_reinstall(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, marker="v1")
            home = fake_bw_home(root)
            self.install_no_studio(home, out)
            dst = palette_dst(home, self.descriptor)
            stale_bak = dst.with_name(dst.name + ".bak")
            (stale_bak / "junk").mkdir(parents=True)
            (stale_bak / "junk" / "x.txt").write_text("stale")
            src = out / "dist" / "palette" / "1.0.0"
            (src / "lib" / "bwextension.ini").write_text("v2")
            self.install_no_studio(home, out)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v2")
            self.assertFalse(stale_bak.exists())

    def test_tmp_replace_failure_restores_backup_and_cleans_tmp(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, marker="v1")
            home = fake_bw_home(root)
            self.install_no_studio(home, out)
            dst = palette_dst(home, self.descriptor)
            tmp_dst = dst.with_name(dst.name + ".tmp")
            backup = dst.with_name(dst.name + ".bak")
            src = out / "dist" / "palette" / "1.0.0"
            (src / "lib" / "bwextension.ini").write_text("v2")
            real_replace = Path.replace

            def flaky_replace(self_path, target):
                if self_path.name == "1.0.0.tmp":
                    raise OSError("replace boom")
                return real_replace(self_path, target)

            with mock.patch.object(Path, "replace", flaky_replace), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(OSError) as ctx:
                installmod.install(self.descriptor, home, out, studio=False)
            self.assertIn("replace boom", str(ctx.exception))
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            self.assertFalse(tmp_dst.exists())
            self.assertFalse(backup.exists())

    def test_dest_none_after_preflight_raises_before_p2(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            paths = buildmod._bw_paths(home)
            java_file = root / "fake-java"
            java_file.write_text("")
            paths = {**paths, "java": java_file, "studio": None}
            with mock.patch.object(buildmod, "_bw_paths", lambda h: paths), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_require_path", lambda *a, **k: None), \
                    mock.patch.object(installmod, "_p2_ius", return_value="example.iu/1.0.0"), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("Studio installation path is missing", str(ctx.exception))
            # Copy/link phases already ran; no install report was persisted.
            self.assertTrue(palette_dst(home, self.descriptor).is_dir())
            self.assertTrue(link_path(home, self.descriptor).is_file())
            self.assertFalse(
                installmod._install_report_path(self.descriptor, home).exists())


class InstallRollbackPhaseTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def upgraded(self, root, marker="v2"):
        out = make_out(root, self.descriptor, marker="v1")
        home = fake_bw_home(root)
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)
        src = out / "dist" / "palette" / "1.0.0"
        (src / "lib" / "bwextension.ini").write_text(marker)
        return home, out

    def test_no_restore_attempt_when_previous_ius_empty(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.upgraded(Path(td))
            write_profile(home, "<unit id='someone.else' version='9'/>")
            calls = []

            def boom(cmd, label):
                calls.append(label)
                raise RuntimeError("boom-install")

            with mock.patch.object(buildmod, "_run_p2", boom), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(RuntimeError):
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertEqual(calls, ["install"])
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["previous_ius"], "")
            self.assertIsNotNone(report["previous_repo"])
            self.assertNotIn("restore", report)
            dst = palette_dst(home, self.descriptor)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")

    def test_link_rollback_oserror_is_swallowed_and_palette_restored(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.upgraded(Path(td))
            dst = palette_dst(home, self.descriptor)
            link = link_path(home, self.descriptor)
            backup_link = link.with_suffix(".link.bak")
            real_replace = Path.replace

            def flaky_replace(self_path, target):
                if self_path.name.endswith(".link.bak"):
                    raise OSError("link restore boom")
                return real_replace(self_path, target)

            with mock.patch.object(Path, "replace", flaky_replace), \
                    mock.patch.object(buildmod, "_run_p2", side_effect=RuntimeError("boom")), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(RuntimeError) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("boom", str(ctx.exception))
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            self.assertTrue(link.is_file())
            self.assertTrue(backup_link.is_file())
            self.assertEqual(read_report(home, self.descriptor)["status"], "failed")

    def test_palette_rollback_oserror_is_swallowed_after_link_restored(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.upgraded(Path(td))
            dst = palette_dst(home, self.descriptor)
            link = link_path(home, self.descriptor)
            old_link = link.read_text()
            real_rmtree = shutil.rmtree

            def flaky_rmtree(path, *args, **kwargs):
                if Path(path) == dst:
                    raise OSError("palette rollback boom")
                return real_rmtree(path, *args, **kwargs)

            with mock.patch.object(installmod.shutil, "rmtree", flaky_rmtree), \
                    mock.patch.object(buildmod, "_run_p2", side_effect=RuntimeError("boom")), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(RuntimeError) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("boom", str(ctx.exception))
            # Link rollback ran first and succeeded; palette rollback failed
            # and was swallowed, leaving the new palette and its .bak behind.
            self.assertEqual(link.read_text(), old_link)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v2")
            self.assertTrue(dst.with_name(dst.name + ".bak").is_dir())
            self.assertEqual(read_report(home, self.descriptor)["status"], "failed")

    def test_collect_failure_propagates_original_error_and_rolls_back(self):
        # If collecting the previous p2 state raises, the except block must
        # see the pre-initialised previous_repo/previous_ius (None/"") rather
        # than masking the real error with UnboundLocalError.
        with tempfile.TemporaryDirectory() as td:
            home, out = self.upgraded(Path(td))
            dst = palette_dst(home, self.descriptor)
            link = link_path(home, self.descriptor)
            backup_link = link.with_suffix(".link.bak")
            with mock.patch.object(installmod, "_collect_previous_p2_state",
                                   side_effect=RuntimeError("boom")), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(RuntimeError) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertEqual(str(ctx.exception), "boom")
            self.assertNotIsInstance(ctx.exception, UnboundLocalError)
            # Filesystem rolled back to v1: backups were consumed restoring it.
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            self.assertTrue(link.is_file())
            self.assertFalse(backup_link.exists())
            self.assertFalse(dst.with_name(dst.name + ".bak").exists())
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["error"], "boom")


class RepairPhaseTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def installed(self, root, java=True):
        out = make_out(root, self.descriptor)
        home = fake_bw_home(root, java=java)
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)
        return home, out

    def test_repair_timestamp_format(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            pattern = r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z$"
            self.assertRegex(result["timestamp"], pattern)
            stored = read_report(home, self.descriptor)["last_repair"]["timestamp"]
            self.assertRegex(stored, pattern)

    def test_only_link_missing_restores_link_only(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            link_path(home, self.descriptor).unlink()
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["actions"], ["restored_link"])
            self.assertTrue(link_path(home, self.descriptor).is_file())

    def test_only_palette_missing_also_rewrites_link(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            shutil.rmtree(palette_dst(home, self.descriptor))
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["actions"], ["restored_palette_files", "restored_link"])
            self.assertTrue(palette_dst(home, self.descriptor).is_dir())

    def test_palette_path_appearing_after_initial_check_is_removed(self):
        # files_ok is assessed before the repair block; a palette path that
        # (re)appears in between is removed before the copy.
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            dst = palette_dst(home, self.descriptor)
            shutil.rmtree(dst)
            real_exists = Path.exists
            real_rmtree = shutil.rmtree
            state = {"dst_checks": 0}
            removed = []

            def flaky_exists(self_path):
                if self_path == dst:
                    state["dst_checks"] += 1
                    return state["dst_checks"] > 1
                return real_exists(self_path)

            def recording_rmtree(path, *args, **kwargs):
                if Path(path) == dst:
                    removed.append(path)
                    return None
                return real_rmtree(path, *args, **kwargs)

            with mock.patch.object(Path, "exists", flaky_exists), \
                    mock.patch.object(installmod.shutil, "rmtree", recording_rmtree), \
                    redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(removed, [dst])
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["actions"], ["restored_palette_files", "restored_link"])

    def test_expected_ius_falls_back_to_report_on_p2_lookup_oserror(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            report_path = installmod._install_report_path(self.descriptor, home)
            report = json.loads(report_path.read_text())
            report["installed_ius"] = "recorded.example/IU/1.0.0"
            report_path.write_text(json.dumps(report))
            with mock.patch.object(installmod, "_p2_ius", side_effect=OSError("content gone")), \
                    redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["expected_ius"], "recorded.example/IU/1.0.0")
            self.assertEqual(result["status"], "ok")

    def test_unreadable_install_report_warns_and_repair_continues(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            report_path = installmod._install_report_path(self.descriptor, home)
            report_path.unlink()
            report_path.mkdir()  # a directory where the report file belongs
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            self.assertIn("could not write install report", err.getvalue())
            dst_report = json.loads(
                (palette_dst(home, self.descriptor) / "install-report.json").read_text())
            self.assertIn("could not parse install-report.json:", dst_report["warning"])
            self.assertEqual(dst_report["last_repair"]["status"], "ok")

    def test_repo_and_expected_ius_come_from_source_when_palette_missing(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            write_profile(home, f"<unit id='{DESIGN_IU}' version='1.0.0'/>"
                                f"<unit id='{MODEL_IU}' version='1.0.0'/>")
            shutil.rmtree(palette_dst(home, self.descriptor))
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=True)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["expected_ius"], VERSIONED_IUS)
            self.assertTrue(result["p2_ok"])
            self.assertEqual(result["actions"], ["restored_palette_files", "restored_link"])

    def test_p2_reinstall_that_still_does_not_match_marks_manual_repair(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            labels = []

            def run_p2(cmd, label):
                labels.append(label)  # profile is deliberately not updated

            with mock.patch.object(buildmod, "_run_p2", run_p2), \
                    redirect_stdout(io.StringIO()) as captured:
                result = installmod.repair(self.descriptor, home, out, studio=True)
            self.assertEqual(labels, ["repair-install"])
            self.assertEqual(result["status"], "manual_repair_required")
            self.assertFalse(result["p2_ok"])
            self.assertIn("reinstalled_p2_ius", result["actions"])
            self.assertNotIn("hint", result)
            self.assertIn("repair status: manual_repair_required", captured.getvalue())

    def test_p2_uninstall_oserror_is_suppressed_during_repair(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))

            def run_p2(cmd, label):
                write_profile(home, f"<unit id='{DESIGN_IU}' version='1.0.0'/>"
                                    f"<unit id='{MODEL_IU}' version='1.0.0'/>")

            with mock.patch.object(installmod, "_p2_uninstall",
                                   side_effect=OSError("uninstall boom")), \
                    mock.patch.object(buildmod, "_run_p2", run_p2), \
                    redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=True)
            self.assertEqual(result["status"], "ok")
            self.assertIn("reinstalled_p2_ius", result["actions"])

    def test_p2_repair_missing_java_propagates_systemexit_without_persisting(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td), java=False)
            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                installmod.repair(self.descriptor, home, out, studio=True)
            self.assertIn("missing bundled JRE java", str(ctx.exception))
            self.assertNotIn("last_repair", read_report(home, self.descriptor))

    def test_p2_hint_wins_over_missing_files_hint_and_action_order(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = fake_bw_home(root)
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, root / "out", studio=True)
            self.assertEqual(result["status"], "manual_repair_required")
            self.assertEqual(result["actions"],
                             ["missing_repo_or_ius_for_p2_repair", "missing_source_dist"])
            self.assertEqual(
                result["hint"],
                "Run 'palettekit build' then 'palettekit install' "
                "(or restore previous IUs from install-report.json).")
            self.assertFalse(result["p2_ok"])
            self.assertFalse(result["files_ok"])
            self.assertFalse(result["link_ok"])


if __name__ == "__main__":
    unittest.main()
