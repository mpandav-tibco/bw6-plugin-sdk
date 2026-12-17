"""Unit tests for palettekit.install with fake BW trees and patched p2.

Covers profile-registry parsing, IU resolution, install preflight/copy/link/
report behaviour, rollback on p2 failure, uninstall and repair. The p2
director is replaced by a recording fake; no Studio installation is needed.
"""

import gzip
import io
import json
import os
import subprocess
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
    "<unit id='com.acme.bw.demotools.palette.demotools.runtime.feature.feature.group' "
    "version='1.0.0'></unit>"
    "</repository>"
)
DESIGN_IU = "com.acme.bw.demotools.palette.demotools.design.feature.feature.group"
MODEL_IU = "com.acme.bw.demotools.palette.demotools.model.feature.feature.group"


def fake_bw_home(root: Path, java=True, launcher=True) -> Path:
    home = root / "tibco"
    (home / "bw" / "6.12" / "system").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    bindir = home / "tibcojre64" / "17" / "bin"
    bindir.mkdir(parents=True)
    if java:
        (bindir / "java").write_text("")
        (bindir / "javac").write_text("")
    if launcher:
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


def write_profile(home: Path, text: str, profile="TIBCOBusinessStudio-4.0.profile",
                  filename="1.profile.gz", mtime=None) -> Path:
    directory = (home / "eclipse-platform" / "bundlepool" / "1.0"
                 / "org.eclipse.equinox.p2.engine" / "profileRegistry" / profile)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    with gzip.open(target, "wt") as fh:
        fh.write(text)
    if mtime is not None:
        os.utime(target, (mtime, mtime))
    return target


def make_out(root: Path, descriptor, content_xml=CONTENT_XML, marker="v1") -> Path:
    out = root / "out"
    src = out / "dist" / "palette" / descriptor.palette.version
    (src / "lib").mkdir(parents=True)
    (src / "lib" / "bwextension.ini").write_text(marker)
    (src / "runtime").mkdir()
    (src / "p2repos").mkdir()
    if content_xml is not None:
        (src / "p2repos" / "content.xml").write_text(content_xml)
    return out


def link_path(home, descriptor):
    return (home / "bw" / "6.12" / "ext" / "palettes"
            / f"{descriptor.palette.package}.{descriptor.palette.name.lower()}.link")


def palette_dst(home, descriptor):
    return (home / "bw" / "palettes" / descriptor.palette.name.lower()
            / descriptor.palette.version)


def read_report(home, descriptor):
    path = installmod._install_report_path(descriptor, home)
    return json.loads(path.read_text())


class ProfileReadingTest(unittest.TestCase):
    def test_no_registry_means_nothing_installed(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "bare"
            self.assertEqual(installmod._read_latest_profile_text(home), "")
            self.assertEqual(installmod._installed_iu_ids(home), set())
            self.assertEqual(installmod._installed_iu_versioned(home), set())

    def test_corrupt_gzip_profile_reads_empty(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            directory = (home / "eclipse-platform" / "bundlepool" / "1.0"
                         / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                         / "TIBCOBusinessStudio-4.0.profile")
            (directory / "9.profile.gz").write_bytes(b"not gzip at all")
            self.assertEqual(installmod._read_latest_profile_text(home), "")
            self.assertEqual(installmod._installed_iu_ids(home), set())

    def test_single_and_double_quoted_units(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            write_profile(home,
                          "<unit id='com.acme.a' version='1.0.0'/>"
                          "<iuProperties id='com.acme.b' version='2.0.0'/>"
                          '<unit id="com.acme.c" version="3.0.0"/>'
                          '<iuProperties id="com.acme.d" version="4.0.0"/>')
            self.assertEqual(installmod._installed_iu_ids(home),
                             {"com.acme.a", "com.acme.b", "com.acme.c", "com.acme.d"})
            # versioned pairs are only collected from <unit> elements
            self.assertEqual(installmod._installed_iu_versioned(home),
                             {"com.acme.a/1.0.0", "com.acme.c/3.0.0"})

    def test_newest_profile_wins(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            write_profile(home, "<unit id='old.iu' version='1'/>",
                          profile="TIBCOBusinessStudio-3.0.profile", mtime=1_000_000)
            write_profile(home, "<unit id='new.iu' version='1'/>",
                          profile="TIBCOBusinessStudio-4.0.profile", mtime=2_000_000)
            self.assertEqual(installmod._installed_iu_ids(home), {"new.iu"})


class InstallReportTest(unittest.TestCase):
    def test_report_path_lowercases_palette_name(self):
        descriptor = load(DEMO)
        path = installmod._install_report_path(descriptor, Path("bw-home"))
        self.assertTrue(str(path).endswith(
            str(Path("bw") / "palettes" / "demotools" / "install-report.json")))

    def test_write_report_to_stable_and_palette_locations(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            dst = palette_dst(home, descriptor)
            dst.mkdir(parents=True)
            installmod._write_install_report(descriptor, home, dst, {"status": "ok"})
            self.assertEqual(read_report(home, descriptor), {"status": "ok"})
            self.assertEqual(json.loads((dst / "install-report.json").read_text()),
                             {"status": "ok"})

    def test_write_report_with_missing_palette_dst_only_writes_stable(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            missing = palette_dst(home, descriptor)
            installmod._write_install_report(descriptor, home, missing, {"status": "ok"})
            self.assertEqual(read_report(home, descriptor), {"status": "ok"})
            self.assertFalse(missing.exists())

    def test_unwritable_stable_report_warns_but_does_not_raise(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "tibco"
            (home / "bw").mkdir(parents=True)
            (home / "bw" / "palettes").write_text("a file blocks the palettes dir")
            err = io.StringIO()
            with redirect_stderr(err):
                installmod._write_install_report(descriptor, home, Path(td) / "missing",
                                                 {"status": "x"})
            self.assertIn("could not write install report", err.getvalue())

    def test_unwritable_palette_copy_warns_but_does_not_raise(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            dst = palette_dst(home, descriptor)
            dst.mkdir(parents=True)
            (dst / "install-report.json").mkdir()  # a directory where the file goes
            err = io.StringIO()
            with redirect_stderr(err):
                installmod._write_install_report(descriptor, home, dst, {"status": "x"})
            self.assertIn("could not write install report", err.getvalue())
            # the stable copy still landed
            self.assertEqual(read_report(home, descriptor), {"status": "x"})


class P2IUsTest(unittest.TestCase):
    def test_versioned_ius_from_content_xml(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(CONTENT_XML)
            ius = installmod._p2_ius(descriptor, None, True, palette_dir)
            self.assertEqual(ius, f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")

    def test_double_quoted_content_xml(self):
        descriptor = load(DEMO)
        xml = CONTENT_XML.replace("'", '"')
        with tempfile.TemporaryDirectory() as td:
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(xml)
            # the resolver regex only matches single-quoted version attributes
            # for feature groups, so it falls back to the synthetic names
            ius = installmod._p2_ius(descriptor, None, True, palette_dir)
            self.assertIn("design.feature.priceorder.feature.group", ius)

    def test_unversioned_filters_to_installed_when_any_installed(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(CONTENT_XML)
            write_profile(home, f"<unit id='{DESIGN_IU}' version='1.0.0'/>")
            self.assertEqual(
                installmod._p2_ius(descriptor, home, False, palette_dir), DESIGN_IU)

    def test_unversioned_empty_when_installed_set_disjoint(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(CONTENT_XML)
            write_profile(home, "<unit id='someone.else' version='9'/>")
            self.assertEqual(installmod._p2_ius(descriptor, home, False, palette_dir), "")

    def test_unversioned_all_when_nothing_installed(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            palette_dir = Path(td) / "pal"
            (palette_dir / "p2repos").mkdir(parents=True)
            (palette_dir / "p2repos" / "content.xml").write_text(CONTENT_XML)
            self.assertEqual(installmod._p2_ius(descriptor, home, False, palette_dir),
                             f"{DESIGN_IU},{MODEL_IU}")

    def test_ius_from_installed_palette_location_via_bw_home(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            dst = palette_dst(home, descriptor)
            (dst / "p2repos").mkdir(parents=True)
            (dst / "p2repos" / "content.xml").write_text(CONTENT_XML)
            self.assertEqual(installmod._p2_ius(descriptor, home, True),
                             f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")

    def test_fallback_single_activity_names(self):
        descriptor = load(DEMO)
        ius = installmod._p2_ius(descriptor, None, True, None)
        self.assertEqual(
            ius,
            "com.acme.bw.demotools.palette.demotools.design.feature.priceorder.feature.group,"
            "com.acme.bw.demotools.palette.demotools.model.feature.feature.group")

    def test_fallback_multi_activity_keeps_one_model_feature(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(
                "palette: {name: Multi, package: com.example.multi, "
                "namespace: 'http://e/multi', version: 1.0.0}\n"
                "activities:\n"
                "  - {name: Alpha, kind: sync, input: [{name: a, type: string}], "
                "output: [{name: b, type: string}]}\n"
                "  - {name: Beta, kind: sync, input: [{name: a, type: string}], "
                "output: [{name: b, type: string}]}\n")
            descriptor = load(path)
            ius = installmod._p2_ius(descriptor, None, True, None)
            self.assertIn(".design.feature.alpha.feature.group", ius)
            self.assertIn(".design.feature.beta.feature.group", ius)
            self.assertIn(".model.feature.feature.group", ius)
            self.assertNotIn(".model.feature.alpha", ius)
            self.assertNotIn(".model.feature.beta", ius)
            self.assertEqual(len(ius.split(",")), 3)


class P2UninstallTest(unittest.TestCase):
    def fake_paths(self, home):
        return {"java": home / "java", "studio": home / "studio-eclipse",
                "touchpoint": home / "touchpoint", "bundlepool": home / "bundlepool"}

    def test_no_previous_palette_prints_and_skips_p2(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            out = io.StringIO()
            with mock.patch.object(buildmod, "_bw_paths", lambda h: self.fake_paths(h)), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_run_p2") as run, \
                    redirect_stdout(out):
                installmod._p2_uninstall(descriptor, home)
            run.assert_not_called()
            self.assertIn("no previous palette version installed", out.getvalue())

    def test_uninstall_targets_only_installed_palette_ius(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            write_profile(home,
                          f"<unit id='{DESIGN_IU}' version='0.9.0'/>"
                          "<unit id='unrelated.iu' version='1'/>")
            seen = []
            with mock.patch.object(buildmod, "_bw_paths", lambda h: self.fake_paths(h)), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_run_p2", lambda cmd, label: seen.append((cmd, label))):
                installmod._p2_uninstall(descriptor, home)
            self.assertEqual(len(seen), 1)
            cmd, label = seen[0]
            self.assertEqual(label, "uninstall")
            self.assertEqual(cmd[cmd.index("-uninstallIU") + 1], DESIGN_IU)
            self.assertIn("-application", cmd)
            self.assertEqual(cmd[cmd.index("-profile") + 1], "TIBCOBusinessStudio-4.0")
            self.assertEqual(cmd[cmd.index("-destination") + 1],
                             str(home / "studio-eclipse"))

    def test_p2_failure_swallowed_unless_strict(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            write_profile(home, f"<unit id='{DESIGN_IU}' version='0.9.0'/>")
            boom = subprocess.CalledProcessError(4, ["java"])
            with mock.patch.object(buildmod, "_bw_paths", lambda h: self.fake_paths(h)), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_run_p2", side_effect=boom), \
                    redirect_stdout(io.StringIO()):
                installmod._p2_uninstall(descriptor, home, strict=False)  # swallowed
                with self.assertRaises(subprocess.CalledProcessError):
                    installmod._p2_uninstall(descriptor, home, strict=True)


class FolderAndRefreshTest(unittest.TestCase):
    def test_remove_palette_folder_if_empty(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "palettes" / "demo"
            installmod._remove_palette_folder_if_empty(folder)  # missing: fine
            folder.mkdir(parents=True)
            (folder / "install-report.json").write_text("{}")
            installmod._remove_palette_folder_if_empty(folder)
            self.assertFalse(folder.exists())
            folder.mkdir(parents=True)
            (folder / "1.0.0").mkdir()
            installmod._remove_palette_folder_if_empty(folder)
            self.assertTrue(folder.exists())

    def test_refresh_without_ant_or_build_xml_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            with mock.patch.object(installmod.subprocess, "run") as run:
                installmod._refresh_studio_launch(home)
            run.assert_not_called()

    def test_refresh_runs_ant_setup_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            ant = home / "tools" / "lib" / "antpackage.jar"
            ant.parent.mkdir(parents=True)
            ant.write_text("")
            bw = home / "bw" / "6.12"
            (bw / "scripts").mkdir(parents=True)
            (bw / "scripts" / "build.xml").write_text("<project/>")
            seen = []
            with mock.patch.object(installmod.subprocess, "run",
                                   lambda cmd, **kw: seen.append((cmd, kw))), \
                    redirect_stdout(io.StringIO()):
                installmod._refresh_studio_launch(home)
            self.assertEqual(len(seen), 1)
            cmd, kwargs = seen[0]
            self.assertIn("org.apache.tools.ant.Main", cmd)
            self.assertIn("setup-bwthor-launch", cmd)
            self.assertTrue(kwargs["check"])

    def test_discard_backups_removes_existing_and_tolerates_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            palette_bak = root / "1.0.0.bak"
            (palette_bak / "f").mkdir(parents=True)
            link_bak = root / "x.link.bak"
            link_bak.write_text("l")
            installmod._discard_backups(palette_bak, link_bak)
            self.assertFalse(palette_bak.exists())
            self.assertFalse(link_bak.exists())
            installmod._discard_backups(root / "missing", root / "missing.link")
            installmod._discard_backups(None, None)


class InstallPreflightTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def test_missing_build_output(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            with self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, Path(td) / "out", studio=False)
            self.assertIn("build output not found", str(ctx.exception))

    def test_studio_preflight_missing_java(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root, java=False)
            with self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("missing bundled JRE java", str(ctx.exception))
            self.assertFalse(palette_dst(home, self.descriptor).exists())

    def test_studio_preflight_missing_destination(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            paths = buildmod._bw_paths(home)
            java_file = root / "fake-java"
            java_file.write_text("")
            paths = {**paths, "java": java_file, "studio": root / "no-studio-here"}
            with mock.patch.object(buildmod, "_bw_paths", lambda h: paths), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("Business Studio installation", str(ctx.exception))

    def test_studio_preflight_missing_launcher(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root, launcher=False)
            with self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("p2 director", str(ctx.exception))

    def test_studio_preflight_missing_p2_repo(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, content_xml=None)
            src = out / "dist" / "palette" / "1.0.0"
            (src / "p2repos").rmdir()
            home = fake_bw_home(root)
            with self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("missing p2 repository", str(ctx.exception))
            self.assertFalse(palette_dst(home, self.descriptor).exists())

    def test_studio_preflight_no_installable_ius(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            with mock.patch.object(installmod, "_p2_ius", return_value=""), \
                    self.assertRaises(SystemExit) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("no installable feature IUs", str(ctx.exception))


class InstallNoStudioTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def test_copy_link_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            with redirect_stdout(io.StringIO()):
                installmod.install(self.descriptor, home, out, studio=False)
            dst = palette_dst(home, self.descriptor)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            link = link_path(home, self.descriptor)
            text = link.read_text()
            self.assertIn("type=bw6", text)
            self.assertIn("layout=bw6ext", text)
            self.assertIn(dst.resolve().as_uri() + "/", text)
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "installed_no_studio")
            self.assertFalse(report["studio"])
            self.assertEqual(report["palette"], "DemoTools")

    def test_reinstall_replaces_and_discards_backups(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, marker="v1")
            home = fake_bw_home(root)
            src = out / "dist" / "palette" / "1.0.0"
            with redirect_stdout(io.StringIO()):
                installmod.install(self.descriptor, home, out, studio=False)
                (src / "lib" / "bwextension.ini").write_text("v2")
                installmod.install(self.descriptor, home, out, studio=False)
            dst = palette_dst(home, self.descriptor)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v2")
            leftovers = list((home / "bw").rglob("*.bak")) + list((home / "bw").rglob("*.tmp"))
            self.assertEqual(leftovers, [])

    def test_stale_tmp_destination_is_removed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            tmp_dst = palette_dst(home, self.descriptor).with_name("1.0.0.tmp")
            tmp_dst.mkdir(parents=True)
            (tmp_dst / "junk").write_text("x")
            with redirect_stdout(io.StringIO()):
                installmod.install(self.descriptor, home, out, studio=False)
            self.assertFalse(tmp_dst.exists())
            self.assertTrue(palette_dst(home, self.descriptor).is_dir())


class InstallStudioTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def test_studio_install_argv_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            seen = []
            with mock.patch.object(buildmod, "_run_p2",
                                   lambda cmd, label: seen.append((cmd, label))), \
                    mock.patch.object(installmod, "_p2_uninstall") as uninstall, \
                    redirect_stdout(io.StringIO()):
                installmod.install(self.descriptor, home, out, studio=True)
            uninstall.assert_called_once()
            self.assertEqual(len(seen), 1)
            cmd, label = seen[0]
            self.assertEqual(label, "install")
            self.assertEqual(cmd[cmd.index("-installIU") + 1],
                             f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")
            self.assertIn("org.eclipse.equinox.p2.director", cmd)
            self.assertEqual(cmd[cmd.index("-profile") + 1], "TIBCOBusinessStudio-4.0")
            metadata = cmd[cmd.index("-metadataRepository") + 1]
            self.assertIn(palette_dst(home, self.descriptor).resolve().as_uri(), metadata)
            self.assertTrue(any("Features Installation" in token for token in cmd))
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "installed")
            self.assertEqual(report["installed_ius"], f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")
            self.assertEqual(report["post_ius_count"], 0)

    def test_already_installed_target_skips_p2(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            write_profile(home,
                          f"<unit id='{DESIGN_IU}' version='1.0.0'/>"
                          f"<unit id='{MODEL_IU}' version='1.0.0'/>")
            with mock.patch.object(buildmod, "_run_p2") as run, \
                    mock.patch.object(installmod, "_p2_uninstall") as uninstall, \
                    redirect_stdout(io.StringIO()) as captured:
                installmod.install(self.descriptor, home, out, studio=True)
            run.assert_not_called()
            uninstall.assert_not_called()
            self.assertIn("already installed; skipping p2 install", captured.getvalue())
            self.assertEqual(read_report(home, self.descriptor)["status"], "already_installed")

    def install_v1_no_studio(self, root, home, out):
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)

    def upgraded_src(self, out, marker="v2"):
        src = out / "dist" / "palette" / "1.0.0"
        (src / "lib" / "bwextension.ini").write_text(marker)
        return src

    def test_rollback_restores_previous_files_and_attempts_p2_restore(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, marker="v1")
            home = fake_bw_home(root)
            self.install_v1_no_studio(root, home, out)
            dst = palette_dst(home, self.descriptor)
            link = link_path(home, self.descriptor)
            old_link = link.read_text()
            self.upgraded_src(out)
            attempts = []

            def flaky(cmd, label):
                attempts.append((cmd, label))
                if label == "install":
                    raise RuntimeError("p2 exploded")

            with mock.patch.object(buildmod, "_run_p2", flaky), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
                installmod.install(self.descriptor, home, out, studio=True)
            # filesystem rolled back to v1
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            self.assertEqual(link.read_text(), old_link)
            self.assertEqual([label for _cmd, label in attempts], ["install", "restore"])
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["restore"], "attempted_success")

    def test_rollback_when_p2_restore_also_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor, marker="v1")
            home = fake_bw_home(root)
            self.install_v1_no_studio(root, home, out)
            self.upgraded_src(out)

            def always_fail(cmd, label):
                raise RuntimeError(f"boom-{label}")

            with mock.patch.object(buildmod, "_run_p2", always_fail), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()) as captured, \
                    self.assertRaises(RuntimeError) as ctx:
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertIn("boom-install", str(ctx.exception))
            text = captured.getvalue()
            self.assertIn("could not restore previous Studio features", text)
            self.assertIn("repair hint:", text)
            dst = palette_dst(home, self.descriptor)
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), "v1")
            report = read_report(home, self.descriptor)
            self.assertEqual(report["status"], "failed")
            self.assertTrue(report["restore"].startswith("failed: RuntimeError: boom-restore"))

    def test_failed_first_install_leaves_no_palette_or_link(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_out(root, self.descriptor)
            home = fake_bw_home(root)
            with mock.patch.object(buildmod, "_run_p2",
                                   side_effect=RuntimeError("boom")), \
                    mock.patch.object(installmod, "_p2_uninstall"), \
                    redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
                installmod.install(self.descriptor, home, out, studio=True)
            self.assertFalse(palette_dst(home, self.descriptor).exists())
            self.assertFalse(link_path(home, self.descriptor).exists())
            self.assertEqual(read_report(home, self.descriptor)["status"], "failed")


class UninstallTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def installed(self, root):
        out = make_out(root, self.descriptor)
        home = fake_bw_home(root)
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)
        return home, out

    def test_uninstall_without_purge_keeps_files(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            with redirect_stdout(io.StringIO()):
                installmod.uninstall(self.descriptor, home, out, studio=False)
            self.assertFalse(link_path(home, self.descriptor).exists())
            self.assertTrue(palette_dst(home, self.descriptor).is_dir())

    def test_uninstall_with_studio_calls_p2_uninstall(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            with mock.patch.object(installmod, "_p2_uninstall") as pun, \
                    redirect_stdout(io.StringIO()):
                installmod.uninstall(self.descriptor, home, out, studio=True)
            pun.assert_called_once_with(self.descriptor, home, strict=False)

    def test_purge_removes_palette_and_empty_folder(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            parent = home / "bw" / "palettes" / "demotools"
            with redirect_stdout(io.StringIO()):
                installmod.uninstall(self.descriptor, home, out, studio=False, purge=True)
            self.assertFalse(palette_dst(home, self.descriptor).exists())
            self.assertFalse(parent.exists())

    def test_purge_keeps_folder_with_other_version(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            other = palette_dst(home, self.descriptor).parent / "0.9.0"
            other.mkdir()
            with redirect_stdout(io.StringIO()):
                installmod.uninstall(self.descriptor, home, out, studio=False, purge=True)
            self.assertTrue(other.is_dir())
            self.assertFalse(palette_dst(home, self.descriptor).exists())

    def test_uninstall_with_nothing_installed_is_fine(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            with redirect_stdout(io.StringIO()):
                installmod.uninstall(self.descriptor, home, Path(td) / "out",
                                     studio=False, purge=True)


class RepairTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(DEMO)

    def installed(self, root, content_xml=CONTENT_XML):
        out = make_out(root, self.descriptor, content_xml=content_xml)
        home = fake_bw_home(root)
        with redirect_stdout(io.StringIO()):
            installmod.install(self.descriptor, home, out, studio=False)
        return home, out

    def test_repair_ok_no_studio(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["files_ok"])
            self.assertTrue(result["link_ok"])
            self.assertTrue(result["p2_ok"])
            self.assertEqual(result["actions"], [])
            # the repair outcome is persisted into the install report
            self.assertEqual(read_report(home, self.descriptor)["last_repair"]["status"], "ok")

    def test_repair_restores_missing_files_and_link(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            dst = palette_dst(home, self.descriptor)
            import shutil
            shutil.rmtree(dst)
            link_path(home, self.descriptor).unlink()
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["actions"], ["restored_palette_files", "restored_link"])
            self.assertTrue((dst / "lib" / "bwextension.ini").is_file())
            self.assertTrue(link_path(home, self.descriptor).is_file())

    def test_repair_without_source_dist_needs_manual_repair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = fake_bw_home(root)
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, root / "out", studio=False)
            self.assertEqual(result["status"], "manual_repair_required")
            self.assertIn("missing_source_dist", result["actions"])
            self.assertIn("build", result["hint"])

    def test_repair_with_corrupt_install_report_still_reports_state(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            installmod._install_report_path(self.descriptor, home).write_text("{not json")
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=False)
            self.assertEqual(result["status"], "ok")
            report = read_report(home, self.descriptor)
            self.assertIn("could not parse install-report.json", report["warning"])

    def test_repair_p2_ok_when_profile_has_expected_ius(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            write_profile(home,
                          f"<unit id='{DESIGN_IU}' version='1.0.0'/>"
                          f"<unit id='{MODEL_IU}' version='1.0.0'/>")
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=True)
            self.assertEqual(result["status"], "ok")
            self.assertTrue(result["p2_ok"])
            self.assertEqual(result["expected_ius"], f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")
            self.assertEqual(result["actions"], [])

    def test_repair_p2_reinstalls_and_recovers(self):
        with tempfile.TemporaryDirectory() as td:
            home, out = self.installed(Path(td))
            seen = []

            def fake_run_p2(cmd, label):
                seen.append((cmd, label))
                # installing the IUs makes them appear in the profile registry
                write_profile(home,
                              f"<unit id='{DESIGN_IU}' version='1.0.0'/>"
                              f"<unit id='{MODEL_IU}' version='1.0.0'/>")

            with mock.patch.object(buildmod, "_run_p2", fake_run_p2), \
                    redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, out, studio=True)
            self.assertEqual(result["status"], "ok")
            self.assertIn("reinstalled_p2_ius", result["actions"])
            self.assertTrue(result["p2_ok"])
            cmd, label = seen[-1]
            self.assertEqual(label, "repair-install")
            self.assertEqual(cmd[cmd.index("-installIU") + 1],
                             f"{DESIGN_IU}/1.0.0,{MODEL_IU}/1.0.0")

    def test_repair_p2_without_repo_or_ius_needs_manual_repair(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = fake_bw_home(root)
            with redirect_stdout(io.StringIO()):
                result = installmod.repair(self.descriptor, home, root / "out", studio=True)
            self.assertEqual(result["status"], "manual_repair_required")
            self.assertIn("missing_repo_or_ius_for_p2_repair", result["actions"])
            self.assertIn("hint", result)


if __name__ == "__main__":
    unittest.main()
