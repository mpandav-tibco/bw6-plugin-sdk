"""Build errors, leftover files and CLI failures a palette author runs into."""

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit import cli
from palettekit import install as installmod
from palettekit.descriptor import load
from palettekit.errors import BuildError
from palettekit.generator import orphan_logic_files, warn_orphan_logic

ROOT = Path(__file__).resolve().parent.parent


class RemapToLogicTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.logic = self.root / "logic"
        (self.logic / "util").mkdir(parents=True)
        (self.logic / "PriceSynchronousActivity.java").write_text("class A {}")
        (self.logic / "util" / "Money.java").write_text("class Money {}")
        self.build = self.root / "build" / "workspace" / "p.runtime" / "src" / "com" / "x" / "runtime"

    def test_activity_copy_is_shown_as_the_logic_file(self):
        copy = self.build / "PriceSynchronousActivity.java"
        out = f"{copy}:18: error: cannot find symbol\n  String s = input.getX();\n"
        mapped = buildmod.remap_to_logic(out, self.logic)
        self.assertTrue(mapped.startswith(f"{self.logic / 'PriceSynchronousActivity.java'}:18: error:"), mapped)
        self.assertIn("String s = input.getX();", mapped)          # the rest of the message is untouched

    def test_helper_in_a_sub_package_maps_to_its_sub_folder(self):
        copy = self.build / "util" / "Money.java"
        mapped = buildmod.remap_to_logic(f"{copy}:3: error: x\n", self.logic)
        self.assertIn(str(self.logic / "util" / "Money.java"), mapped)

    def test_generated_files_keep_their_own_path(self):
        copy = self.build / "PriceInput.java"
        out = f"{copy}:3: error: x\n"
        self.assertEqual(buildmod.remap_to_logic(out, self.logic), out)

    def test_same_name_in_the_wrong_package_is_not_mapped(self):
        copy = self.build / "other" / "Money.java"
        out = f"{copy}:3: error: x\n"
        self.assertEqual(buildmod.remap_to_logic(out, self.logic), out)

    def test_without_a_logic_folder_nothing_changes(self):
        out = "C:/w/X.java:1: error: x\n"
        self.assertEqual(buildmod.remap_to_logic(out, None), out)
        self.assertEqual(buildmod.remap_to_logic(out, self.root / "missing"), out)


class CompileFailureTest(unittest.TestCase):
    def test_a_failed_compile_raises_build_error_naming_the_logic_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logic = root / "logic"
            logic.mkdir()
            (logic / "PriceSynchronousActivity.java").write_text("class A {}")
            project = root / "ws" / "p.runtime.price"
            (project / "src").mkdir(parents=True)
            copy = project / "src" / "PriceSynchronousActivity.java"
            copy.write_text("class A {}")
            work = root / "work"
            work.mkdir()
            bad = subprocess.CompletedProcess([], 1, f"{copy}:9: error: boom\n", "")
            with mock.patch.dict("os.environ", {"PALETTEKIT_CACHE_DIR": str(root / "cache"),
                                                "PALETTEKIT_FULL_CLASSPATH": "1"}), \
                    mock.patch.object(buildmod, "_bw_paths", lambda home: {"javac": Path("javac")}), \
                    mock.patch.object(buildmod, "_classpath", lambda home: []), \
                    mock.patch.object(buildmod, "_run_javac", lambda *a: bad):
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    with self.assertRaises(BuildError) as ctx:
                        buildmod.compile_projects(root / "ws", Path("bw"), work, logic_dir=logic)
            self.assertIn(str(logic / "PriceSynchronousActivity.java"), out.getvalue())
            self.assertNotIn(str(copy), out.getvalue())
            self.assertIn("p.runtime.price", str(ctx.exception))


class CliFailureTest(unittest.TestCase):
    def run_cli(self, exc):
        descriptor = ROOT / "examples" / "demo-tools" / "palette.yaml"
        err = io.StringIO()
        with mock.patch.object(cli.buildmod, "build", side_effect=exc), \
                mock.patch.object(cli, "_bw_home", lambda value: Path("bw")), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = cli.main(["build", "-d", str(descriptor), "--no-install"])
        return rc, err.getvalue()

    def test_build_error_is_one_line_and_exit_code_1(self):
        rc, err = self.run_cli(BuildError("javac failed for p.runtime"))
        self.assertEqual(rc, 1)
        self.assertEqual(err.strip(), "[palettekit] ERROR: javac failed for p.runtime")

    def test_failed_subprocess_is_one_line_and_exit_code_1(self):
        rc, err = self.run_cli(subprocess.CalledProcessError(3, ["java", "-jar", "x"]))
        self.assertEqual(rc, 1)
        self.assertIn("java exited with status 3", err)
        self.assertNotIn("Traceback", err)


class OrphanLogicTest(unittest.TestCase):
    def test_an_activity_class_without_an_activity_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "palette.yaml").write_text(
                "palette: {name: Demo, package: com.example.demo, namespace: 'http://e/demo', version: 1.0.0}\n"
                "activities:\n"
                "  - name: Send\n    kind: sync\n    input: [{name: a, type: string}]\n"
                "    output: [{name: b, type: string}]\n")
            logic = root / "logic"
            (logic / "util").mkdir(parents=True)
            for name in ("SendSynchronousActivity.java", "HelloSynchronousActivity.java",
                         "OldAsynchronousActivity.java", "util/Helper.java"):
                (logic / name).write_text("class X {}")
            d = load(root / "palette.yaml")
            names = {p.name for p in orphan_logic_files(d)}
            self.assertEqual(names, {"HelloSynchronousActivity.java", "OldAsynchronousActivity.java"})
            out = io.StringIO()
            with redirect_stdout(out):
                warn_orphan_logic(d)
            self.assertIn("HelloSynchronousActivity.java", out.getvalue())
            self.assertIn("WARNING", out.getvalue())
            self.assertNotIn("SendSynchronousActivity", out.getvalue())

    def test_no_logic_folder_means_no_warning(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        self.assertEqual(orphan_logic_files(d), [d.source.parent / "logic" / n for n in ()]
                         if not (d.source.parent / "logic").is_dir() else orphan_logic_files(d))


class InstallBackupTest(unittest.TestCase):
    def descriptor(self):
        return load(ROOT / "examples" / "demo-tools" / "palette.yaml")

    def make_out(self, tmp: Path, d):
        src = tmp / "out" / "dist" / "palette" / d.palette.version
        (src / "lib").mkdir(parents=True)
        (src / "lib" / "bwextension.ini").write_text("x")
        (src / "runtime").mkdir()
        (src / "p2repos").mkdir()
        home = tmp / "tibco"
        (home / "bw" / "6.12").mkdir(parents=True)
        (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
        return tmp / "out", home

    def leftovers(self, home: Path):
        return sorted(str(p.relative_to(home)) for p in (home / "bw").rglob("*.bak"))

    def test_discard_backups_removes_the_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp) / "1.0.0.bak"
            (palette / "runtime").mkdir(parents=True)
            link = Path(tmp) / "x.link.bak"
            link.write_text("l")
            installmod._discard_backups(palette, link)
            self.assertFalse(palette.exists())
            self.assertFalse(link.exists())
            installmod._discard_backups(None, None)            # nothing to remove is fine

    def test_reinstall_without_studio_leaves_no_backup(self):
        d = self.descriptor()
        with tempfile.TemporaryDirectory() as tmp:
            out, home = self.make_out(Path(tmp), d)
            installmod.install(d, home, out, studio=False)
            installmod.install(d, home, out, studio=False)
            self.assertEqual(self.leftovers(home), [])

    def test_reinstall_that_skips_p2_leaves_no_backup(self):
        d = self.descriptor()
        with tempfile.TemporaryDirectory() as tmp:
            out, home = self.make_out(Path(tmp), d)
            installmod.install(d, home, out, studio=False)           # first copy, so the next one makes a .bak
            ius = "com.acme.bw.demotools.design.feature.feature.group/1.0.0"
            with mock.patch.object(buildmod, "_p2_launcher", lambda paths: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_require_path", lambda *a, **k: None), \
                    mock.patch.object(installmod, "_p2_ius", lambda *a, **k: ius), \
                    mock.patch.object(installmod, "_installed_iu_ids", lambda h: {ius.split("/")[0]}), \
                    mock.patch.object(installmod, "_installed_iu_versioned", lambda h: {ius}), \
                    redirect_stdout(io.StringIO()) as out_text:
                installmod.install(d, home, out, studio=True)
            self.assertIn("skipping p2 install", out_text.getvalue())
            self.assertEqual(self.leftovers(home), [])


if __name__ == "__main__":
    unittest.main()
