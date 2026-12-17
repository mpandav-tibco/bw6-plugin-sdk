"""Unit tests for palettekit.build path/command logic with fake BW trees.

No real javac, p2 director or BusinessWorks installation is invoked:
subprocess entry points are patched and every tree lives in a temp dir.
"""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.errors import BuildError

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "demo-tools" / "palette.yaml"


def fake_bw_home(root: Path, java=True, javac=True, launcher=True) -> Path:
    home = root / "tibco"
    (home / "bw" / "6.12" / "system").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse" / "configuration").mkdir(parents=True)
    bindir = home / "tibcojre64" / "17" / "bin"
    bindir.mkdir(parents=True)
    if java:
        (bindir / "java").write_text("")
    if javac:
        (bindir / "javac").write_text("")
    if launcher:
        plugins = home / "tools" / "p2director" / "eclipse" / "plugins"
        plugins.mkdir(parents=True)
        (plugins / "org.eclipse.equinox.launcher_1.2.3.jar").write_text("")
    profile = (home / "eclipse-platform" / "bundlepool" / "1.0"
               / "org.eclipse.equinox.p2.engine" / "profileRegistry"
               / "TIBCOBusinessStudio-4.0.profile")
    profile.mkdir(parents=True)
    return home


def write_jar(path: Path, *classes: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
        for name in classes:
            zf.writestr(name, b"\xca\xfe\xba\xbe")
    return str(path)


class ReadWriteFinalizeTest(unittest.TestCase):
    def test_write_creates_parents_and_read_round_trips(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "a" / "b" / "f.txt"
            buildmod._write(path, "héllo\n")
            self.assertEqual(buildmod._read(path), "héllo\n")

    def test_finalize_versions_replaces_qualifier_but_skips_binaries(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            (ws / "sub").mkdir(parents=True)
            (ws / "MANIFEST.MF").write_text("Bundle-Version: 1.0.0.qualifier\n")
            (ws / "sub" / "plugin.xml").write_text("<x version='.qualifier'/>\n")
            (ws / "plain.txt").write_text("no marker here\n")
            for name in ("img.png", "lib.jar", "C.class"):
                (ws / name).write_text(".qualifier")
            buildmod.finalize_versions(ws, "202601011200")
            self.assertIn("1.0.0.202601011200", (ws / "MANIFEST.MF").read_text())
            self.assertIn(".202601011200", (ws / "sub" / "plugin.xml").read_text())
            self.assertEqual((ws / "plain.txt").read_text(), "no marker here\n")
            for name in ("img.png", "lib.jar", "C.class"):
                self.assertEqual((ws / name).read_text(), ".qualifier")

    def test_finalize_versions_on_missing_workspace_is_noop(self):
        with tempfile.TemporaryDirectory() as td:
            buildmod.finalize_versions(Path(td) / "missing", "q1")


class JreAndPathsTest(unittest.TestCase):
    def test_find_jre_bin_falls_back_to_macos_path_when_absent(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            found = buildmod._find_jre_bin(home, "java")
            self.assertEqual(found, home / "tibcojre64" / "17" / "Contents" / "Home" / "bin" / "java")

    def test_find_jre_bin_candidate_order(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            mac11 = home / "tibcojre64" / "11" / "Contents" / "Home" / "bin" / "javac"
            mac11.parent.mkdir(parents=True)
            mac11.write_text("")
            self.assertEqual(buildmod._find_jre_bin(home, "javac"), mac11)
            linux17 = home / "tibcojre64" / "17" / "bin" / "javac"
            linux17.parent.mkdir(parents=True)
            linux17.write_text("")
            self.assertEqual(buildmod._find_jre_bin(home, "javac"), mac11)  # mac layout wins
            exe = home / "tibcojre64" / "11" / "bin" / "java.exe"
            exe.parent.mkdir(parents=True)
            exe.write_text("")
            self.assertEqual(buildmod._find_jre_bin(home, "java"), exe)

    def test_bw_paths_keys(self):
        with tempfile.TemporaryDirectory() as td:
            home = fake_bw_home(Path(td))
            paths = buildmod._bw_paths(home)
            self.assertEqual(paths["bw"], home / "bw" / "6.12")
            self.assertEqual(paths["studio"], home / "studio" / "4.0" / "eclipse")
            self.assertTrue(paths["java"].is_file())
            self.assertTrue(str(paths["p2dir"]).endswith("p2director/eclipse")
                            or "p2director" in str(paths["p2dir"]))

    def test_cache_root_env_and_default(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": td}):
                self.assertEqual(buildmod._cache_root(), Path(td))
            env = {k: v for k, v in os.environ.items() if k != "PALETTEKIT_CACHE_DIR"}
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(Path, "home", return_value=Path(td)):
                self.assertEqual(buildmod._cache_root(), Path(td) / ".cache" / "palettekit")


class JarOrderingTest(unittest.TestCase):
    def test_jar_identity(self):
        self.assertEqual(buildmod._jar_identity(Path("com.x_1.2.3.jar")), ("com.x", (1, 2, 3)))
        self.assertEqual(buildmod._jar_identity(Path("com.x_6.10.0.v2024.jar")), ("com.x", (6, 10, 0)))
        self.assertEqual(buildmod._jar_identity(Path("plain.jar")), ("plain.jar", ()))
        self.assertEqual(buildmod._jar_identity(Path("nover.txt")), ("nover.txt", ()))

    def test_ordered_jars_groups_by_bundle_newest_first(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for name in ("b.lib_1.0.0.jar", "a.lib_1.9.jar", "a.lib_1.10.jar",
                         "a.lib_2.0.jar", "plain.jar"):
                (root / name).write_text("")
            ordered = [p.name for p in buildmod._ordered_jars(root)]
            self.assertEqual(ordered, ["a.lib_2.0.jar", "a.lib_1.10.jar", "a.lib_1.9.jar",
                                       "b.lib_1.0.0.jar", "plain.jar"])

    def test_entry_identity(self):
        self.assertEqual(buildmod._entry_identity("/x/com.y_3.2.1.jar"), "com.y")
        self.assertEqual(buildmod._entry_identity("/x/exploded"), "/x/exploded")


class ClasspathTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = fake_bw_home(self.root)
        bw = self.home / "bw" / "6.12"
        (bw / "system" / "hotfix" / "shared").mkdir(parents=True)
        (bw / "system" / "shared").mkdir(parents=True)
        (bw / "p2repos" / "plugins").mkdir(parents=True)
        touch = (self.home / "eclipse-platform" / "bundlepool" / "1.0"
                 / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
        touch.mkdir(parents=True)
        write_jar(bw / "system" / "hotfix" / "shared" / "api_2.0.0.jar", "api/A.class")
        write_jar(bw / "system" / "shared" / "api_1.0.0.jar", "api/A.class")
        write_jar(bw / "system" / "shared" / "util_1.0.0.jar", "util/U.class")
        write_jar(bw / "p2repos" / "plugins" / "plug_1.0.0.jar", "plug/P.class")
        write_jar(touch / "touch_1.0.0.jar", "touch/T.class")
        exploded = bw / "system" / "shared" / "exploded.bundle"
        (exploded / "META-INF").mkdir(parents=True)
        (exploded / "META-INF" / "MANIFEST.MF").write_text("Manifest-Version: 1.0\n")
        (bw / "system" / "shared" / "notabundle").mkdir()
        swt_name = {"win32": "org.eclipse.swt.win32.win32.x86_64_4.20.0.jar",
                    "linux": "org.eclipse.swt.gtk.linux.x86_64_4.20.0.jar",
                    "darwin": "org.eclipse.swt.cocoa.macosx.aarch64_4.20.0.jar"}[
            "win32" if sys.platform.startswith("win") else
            "linux" if sys.platform.startswith("linux") else "darwin"]
        write_jar(self.home / "p2repos" / swt_name, "swt/S.class")
        write_jar(self.home / "p2repos" / "javax.xml.bind_2.3.0.jar", "jaxb/J.class")
        self.cache = self.root / "cache"
        self.env = mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(self.cache)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_classpath_order_hotfix_first_and_extras(self):
        cp = buildmod._classpath(self.home)
        names = [Path(c).name for c in cp]
        self.assertLess(names.index("api_2.0.0.jar"), names.index("api_1.0.0.jar"))
        self.assertIn("util_1.0.0.jar", names)
        self.assertIn("plug_1.0.0.jar", names)
        self.assertIn("touch_1.0.0.jar", names)
        self.assertIn("javax.xml.bind_2.3.0.jar", names)
        self.assertTrue(any(n.startswith("org.eclipse.swt.") for n in names))
        self.assertTrue(any(c.endswith("exploded.bundle") for c in cp))
        self.assertFalse(any(c.endswith("notabundle") for c in cp))
        self.assertEqual(len(cp), len(set(cp)))  # de-duplicated

    def test_classpath_cache_hit_and_corrupt_cache_rebuilds(self):
        first = buildmod._classpath(self.home)
        cache_file = next(self.cache.glob("classpath-*.json"))
        cache_file.write_text(json.dumps(["sentinel-entry"]))
        self.assertEqual(buildmod._classpath(self.home), ["sentinel-entry"])
        cache_file.write_text("not json {")
        self.assertEqual(buildmod._classpath(self.home), first)

    def test_classpath_stamp_missing_roots_are_zero(self):
        stamp = buildmod._classpath_stamp(fake_bw_home(self.root / "stamp-case"))
        self.assertEqual(stamp[0], buildmod._CLASSPATH_SCHEME)
        self.assertTrue(all(value == 0 for _path, value in stamp[1:]))

    def test_package_index_cached_corrupt_and_wrong_length(self):
        entries = [write_jar(self.root / "j" / "a_1.0.jar", "a/A.class"),
                   write_jar(self.root / "j" / "b_1.0.jar", "b/B.class")]
        index = buildmod._package_index(self.home, entries)
        self.assertEqual(index["a"], [0])
        self.assertEqual(index["b"], [1])
        cache_file = next(self.cache.glob("pkgindex-*.json"))
        cache_file.write_text("broken {")
        self.assertEqual(buildmod._package_index(self.home, entries)["a"], [0])
        data = json.loads(cache_file.read_text())
        data["entries"] = 999
        cache_file.write_text(json.dumps(data))
        self.assertEqual(buildmod._package_index(self.home, entries)["b"], [1])

    def test_package_index_write_failure_is_swallowed(self):
        entries = [write_jar(self.root / "j2" / "a_1.0.jar", "a/A.class")]
        blocker = self.root / "blocker"
        blocker.write_text("file, not a dir")
        with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(blocker)}):
            index = buildmod._package_index(self.home, entries)
        self.assertEqual(index["a"], [0])


class ExtendedPrefixTest(unittest.TestCase):
    def test_strip_extended_prefix(self):
        strip = buildmod._strip_extended_prefix
        self.assertEqual(strip("\\\\?\\C:\\a\\b"), "C:\\a\\b")
        self.assertEqual(strip("\\\\?\\UNC\\srv\\share\\x"), "\\\\srv\\share\\x")
        self.assertEqual(strip("C:\\plain"), "C:\\plain")
        self.assertEqual(strip("/posix/path"), "/posix/path")

    def test_native_path_is_absolute_without_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            result = buildmod._native_path(Path(td) / "x")
            self.assertTrue(result.is_absolute())
            self.assertFalse(str(result).startswith("\\\\?\\"))


class CodegenCacheKeyTest(unittest.TestCase):
    def test_key_tracks_model_files_and_missing_dir_is_stable(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "p.model"
            self.assertEqual(buildmod._codegen_cache_key(project),
                             buildmod._codegen_cache_key(project))
            (project / "model").mkdir(parents=True)
            (project / "model" / "a.ecore").write_text("<x/>")
            first = buildmod._codegen_cache_key(project)
            self.assertEqual(first, buildmod._codegen_cache_key(project))
            (project / "model" / "a.ecore").write_text("<y/>")
            self.assertNotEqual(first, buildmod._codegen_cache_key(project))


class LearnedClasspathTest(unittest.TestCase):
    def home(self, root):
        return fake_bw_home(Path(root))

    def test_load_save_round_trip_dedupes_and_sorts(self):
        with tempfile.TemporaryDirectory() as td:
            home = self.home(td)
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": td}):
                self.assertEqual(buildmod._load_learned(home), {})
                buildmod._save_learned(home, {"model": ["b.B", "a.A", "b.B"]})
                self.assertEqual(buildmod._load_learned(home), {"model": ["a.A", "b.B"]})

    def test_corrupt_learned_file_loads_empty(self):
        with tempfile.TemporaryDirectory() as td:
            home = self.home(td)
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": td}):
                buildmod._learned_path(home).parent.mkdir(parents=True, exist_ok=True)
                buildmod._learned_path(home).write_text("{broken")
                self.assertEqual(buildmod._load_learned(home), {})

    def test_save_failure_is_swallowed(self):
        with tempfile.TemporaryDirectory() as td:
            home = self.home(td)
            blocker = Path(td) / "file"
            blocker.write_text("x")
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(blocker)}):
                buildmod._save_learned(home, {"model": ["a.A"]})  # must not raise


class RunJavacTest(unittest.TestCase):
    def test_argfile_and_argv(self):
        seen = {}

        def fake_run(cmd, **kwargs):
            seen["cmd"] = cmd
            seen["kwargs"] = kwargs
            seen["argfile"] = Path(cmd[1][1:]).read_text(encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            with mock.patch.object(buildmod.subprocess, "run", fake_run):
                proc = buildmod._run_javac(Path("javac"), work, Path("proj"),
                                           ["A.java", "B.java"], ["one.jar", "two.jar"])
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(seen["cmd"][0], "javac")
            self.assertTrue(seen["cmd"][1].startswith("@"))
            self.assertIn("-nowarn", seen["argfile"])
            self.assertIn("-cp", seen["argfile"])
            self.assertIn("one.jar" + os.pathsep + "two.jar", seen["argfile"])
            self.assertIn("A.java", seen["argfile"])
            self.assertFalse(seen["kwargs"]["check"])


class EmfCodegenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.workspace = self.root / "ws"
        self.workspace.mkdir()
        self.work = self.root / "work"
        self.work.mkdir()
        self.cache = self.root / "cache"
        self.env = mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(self.cache)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.paths = {"java": Path("java"), "studio": self.root / "studio"}
        (self.root / "studio" / "configuration").mkdir(parents=True)

    def test_no_model_projects_means_no_launch(self):
        with mock.patch.object(buildmod, "_bw_paths", lambda home: self.paths), \
                mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                mock.patch.object(buildmod.subprocess, "run") as run:
            buildmod.run_emf_codegen(self.workspace, Path("bw"), self.work)
        run.assert_not_called()

    def make_model_project(self, name="p.model.one"):
        project = self.workspace / name
        (project / "model").mkdir(parents=True)
        (project / "model" / "a.genmodel").write_text("<x/>")
        (project / "model" / "a.ecore").write_text("<y/>")
        return project

    def test_cached_codegen_copies_source_without_launch(self):
        project = self.make_model_project()
        key = buildmod._codegen_cache_key(project)
        cached_src = self.cache / "emf" / key / "src" / "p"
        cached_src.mkdir(parents=True)
        (cached_src / "G.java").write_text("class G {}")
        (project / "src").mkdir()
        (project / "src" / "Stale.java").write_text("stale")
        with mock.patch.object(buildmod, "_bw_paths", lambda home: self.paths), \
                mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                mock.patch.object(buildmod.subprocess, "run") as run, \
                redirect_stdout(io.StringIO()):
            buildmod.run_emf_codegen(self.workspace, Path("bw"), self.work)
        run.assert_not_called()
        self.assertTrue((project / "src" / "p" / "G.java").is_file())
        self.assertFalse((project / "src" / "Stale.java").exists())

    def test_cold_codegen_launches_emf_with_private_configuration(self):
        project = self.make_model_project()
        seen = []

        def fake_run(cmd, **kwargs):
            seen.append(cmd)
            target = Path(cmd[cmd.index("-model") + 2])
            (target / "src" / "p").mkdir(parents=True)
            (target / "src" / "p" / "G.java").write_text("class G {}")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(buildmod, "_bw_paths", lambda home: self.paths), \
                mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                mock.patch.object(buildmod.subprocess, "run", fake_run), \
                redirect_stdout(io.StringIO()):
            buildmod.run_emf_codegen(self.workspace, Path("bw"), self.work)
        self.assertEqual(len(seen), 1)
        cmd = seen[0]
        self.assertIn("org.eclipse.emf.codegen.ecore.Generator", cmd)
        configuration = Path(cmd[cmd.index("-configuration") + 1])
        self.assertNotEqual(configuration, self.root / "studio" / "configuration")
        self.assertIn(str(self.work), str(configuration))
        self.assertTrue((project / "src" / "p" / "G.java").is_file())
        key = buildmod._codegen_cache_key(project)
        self.assertTrue((self.cache / "emf" / key / "src").is_dir())

    def test_every_genmodel_is_generated_and_merged(self):
        project = self.make_model_project()
        (project / "model" / "b.genmodel").write_text("<x/>")
        seen = []

        def fake_run(cmd, **kwargs):
            genmodel = Path(cmd[cmd.index("-model") + 1])
            seen.append(genmodel)
            target = Path(cmd[cmd.index("-model") + 2])
            (target / "src" / genmodel.stem).mkdir(parents=True)
            (target / "src" / genmodel.stem / "G.java").write_text("class G {}")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(buildmod, "_bw_paths", lambda home: self.paths), \
                mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                mock.patch.object(buildmod.subprocess, "run", fake_run), \
                redirect_stdout(io.StringIO()):
            buildmod.run_emf_codegen(self.workspace, Path("bw"), self.work)
        self.assertEqual({p.stem for p in seen}, {"a", "b"})
        cached = self.cache / "emf" / buildmod._codegen_cache_key(project) / "src"
        self.assertEqual({p.name for p in cached.iterdir()}, {"a", "b"})
        self.assertEqual({p.name for p in (project / "src").iterdir()}, {"a", "b"})

    def test_codegen_without_output_raises_with_tail_of_output(self):
        self.make_model_project()
        noisy = "\n".join([f"line {i}" for i in range(60)] + ["final boom"])

        def fake_run(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 1, noisy, "")

        with mock.patch.object(buildmod, "_bw_paths", lambda home: self.paths), \
                mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                mock.patch.object(buildmod.subprocess, "run", fake_run), \
                redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            buildmod.run_emf_codegen(self.workspace, Path("bw"), self.work)
        self.assertIn("produced no Java for p.model.one", str(ctx.exception))
        self.assertIn("final boom", str(ctx.exception))
        self.assertNotIn("line 0\n", str(ctx.exception))


class CompileProjectsPathsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.workspace = self.root / "ws"
        self.work = self.root / "work"
        self.work.mkdir()
        self.cache = self.root / "cache"
        self.patches = [
            mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(self.cache),
                                         "PALETTEKIT_FULL_CLASSPATH": "1"}),
            mock.patch.object(buildmod, "_bw_paths", lambda home: {"javac": Path("javac")}),
            mock.patch.object(buildmod, "_classpath", lambda home: ["base.jar"]),
        ]
        for patch in self.patches:
            patch.start()
        self.addCleanup(self._stop_patches)
        self.calls = []

    def _stop_patches(self):
        for patch in self.patches:
            patch.stop()

    def project(self, name, custom=False):
        project = self.workspace / name
        (project / "src").mkdir(parents=True)
        (project / "src" / "X.java").write_text("class X {}\n")
        if custom:
            (project / "src-custom").mkdir()
            (project / "src-custom" / "Y.java").write_text("class Y {}\n")
        return project

    def fake_javac(self, returncode=0, stdout="", stderr=""):
        def run(javac, work, project, sources, classpath):
            self.calls.append((project.name, list(sources), list(classpath)))
            return subprocess.CompletedProcess([], returncode, stdout, stderr)
        return mock.patch.object(buildmod, "_run_javac", run)

    def test_full_classpath_compile_includes_both_source_roots(self):
        self.project("p.model.one", custom=True)
        self.project("p.design.one")
        self.project("p.runtime.one")
        with self.fake_javac():
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        by_name = {name: sources for name, sources, _cp in self.calls}
        self.assertEqual(len(by_name["p.model.one"]), 2)  # src + src-custom
        self.assertEqual(len(by_name["p.design.one"]), 1)
        design_cp = next(cp for name, _s, cp in self.calls if name == "p.design.one")
        self.assertIn(str(self.workspace / "p.model.one"), design_cp)  # upstream output
        self.assertIn("base.jar", design_cp)

    def test_project_without_sources_is_skipped(self):
        (self.workspace / "p.model.empty").mkdir(parents=True)
        with self.fake_javac():
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertEqual(self.calls, [])

    def test_parallel_model_projects(self):
        self.project("p.model.a")
        self.project("p.model.b")
        with self.fake_javac():
            buildmod.compile_projects(self.workspace, Path("bw"), self.work, jobs=2)
        self.assertEqual({name for name, _s, _cp in self.calls}, {"p.model.a", "p.model.b"})

    def test_compile_failure_raises_build_error(self):
        self.project("p.model.one")
        with self.fake_javac(returncode=1, stdout="X.java:1: error: boom\n"), \
                self.assertRaises(BuildError) as ctx:
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertIn("javac failed for p.model.one", str(ctx.exception))

    def test_narrowed_classpath_success(self):
        # entries for the selector: one jar providing the imported package
        jar = write_jar(self.root / "jars" / "need_1.0.jar", "need/A.class")
        project = self.project("p.model.one")
        (project / "src" / "X.java").write_text("import need.A;\nclass X {}\n")
        with mock.patch.dict(os.environ, {"PALETTEKIT_FULL_CLASSPATH": "0"}), \
                mock.patch.object(buildmod, "_classpath", lambda home: [jar]), \
                mock.patch.object(buildmod, "_classpath_stamp", lambda home: ("t",)), \
                self.fake_javac():
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertEqual(self.calls[0][2], [jar])

    def test_narrowed_classpath_falls_back_to_full_when_widening_fails(self):
        jar = write_jar(self.root / "jars2" / "need_1.0.jar", "need/A.class")
        other = write_jar(self.root / "jars2" / "other_1.0.jar", "other/O.class")
        project = self.project("p.model.one")
        (project / "src" / "X.java").write_text("import need.A;\nclass X {}\n")

        def behaviour(javac, work, project_, sources, classpath):
            self.calls.append((project_.name, list(sources), list(classpath)))
            if other in classpath:
                return subprocess.CompletedProcess([], 0, "", "")
            # the error names nothing the selector can widen with, so the
            # narrowed attempt cannot converge and the full classpath is used
            return subprocess.CompletedProcess([], 1, "", "cannot find symbol\n")

        with mock.patch.dict(os.environ, {"PALETTEKIT_FULL_CLASSPATH": "0"}), \
                mock.patch.object(buildmod, "_classpath", lambda home: [jar, other]), \
                mock.patch.object(buildmod, "_classpath_stamp", lambda home: ("t2",)), \
                mock.patch.object(buildmod, "_run_javac", behaviour):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertTrue(self.calls)
        # the final attempt is the full classpath (both jars), after the
        # narrowed attempt (only the imported jar) failed
        self.assertEqual(self.calls[0][2], [jar])
        self.assertEqual(self.calls[-1][2], [jar, other])


class BundleVersionJarCopyTest(unittest.TestCase):
    def make_project(self, ws, name, manifest=None, files=None):
        project = ws / name
        project.mkdir(parents=True)
        if manifest is not None:
            (project / "META-INF").mkdir()
            (project / "META-INF" / "MANIFEST.MF").write_text(manifest)
        for rel, text in (files or {}).items():
            target = project / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        return project

    def test_bundle_version_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            with_ver = self.make_project(ws, "a", "Bundle-Version: 9.9.9\n")
            without = self.make_project(ws, "b", "Manifest-Version: 1.0\n")
            bare = self.make_project(ws, "c")
            self.assertEqual(buildmod._bundle_version(with_ver, "1.0.0"), "9.9.9")
            self.assertEqual(buildmod._bundle_version(without, "1.0.0"), "1.0.0")
            self.assertEqual(buildmod._bundle_version(bare, "2.0.0"), "2.0.0")

    def test_jar_plugins_kinds_skips_and_model_dual_target(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            dist = Path(td) / "dist"
            self.make_project(ws, "p.runtime.one", "Bundle-Version: 9.9.9\n", {
                "data.txt": "data", "src/Skip.java": "class S{}", ".project": "skip",
                "build.properties": "skip", ".classpath": "skip", ".DS_Store": "skip",
                ".settings/prefs": "skip", "src-custom/Skip2.java": "x"})
            self.make_project(ws, "p.design.one", "Manifest-Version: 1.0\n", {"d.txt": "d"})
            self.make_project(ws, "p.model.one", "Manifest-Version: 1.0\n", {"m.txt": "m"})
            self.make_project(ws, "plain.runtime", "Manifest-Version: 1.0\n", {"r.txt": "r"})
            self.make_project(ws, "p.runtime.feature", "Manifest-Version: 1.0\n", {"f.txt": "f"})
            self.make_project(ws, "p.nomanifest", None, {"n.txt": "n"})
            with redirect_stdout(io.StringIO()):
                buildmod.jar_plugins(ws, dist, "1.0.0")
            runtime_jar = dist / "runtime" / "plugins" / "p.runtime.one_9.9.9.jar"
            self.assertTrue(runtime_jar.is_file())
            with zipfile.ZipFile(runtime_jar) as zf:
                names = zf.namelist()
            self.assertIn("META-INF/MANIFEST.MF", names)
            self.assertIn("data.txt", names)
            self.assertNotIn("src/Skip.java", names)
            self.assertNotIn(".project", names)
            self.assertNotIn("build.properties", names)
            self.assertTrue((dist / "design" / "plugins" / "p.design.one_1.0.0.jar").is_file())
            self.assertTrue((dist / "design" / "plugins" / "p.model.one_1.0.0.jar").is_file())
            self.assertTrue((dist / "runtime" / "plugins" / "p.model.one_1.0.0.jar").is_file())
            self.assertTrue((dist / "runtime" / "plugins" / "plain.runtime_1.0.0.jar").is_file())
            self.assertFalse(any(dist.rglob("*feature*.jar")))

    def test_jar_plugins_includes_source_resources(self):
        # messages.properties sits in src-custom next to Messages.java; the jar
        # must carry it at its package path, the .java sources stay out.
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            dist = Path(td) / "dist"
            self.make_project(ws, "p.model.one", "Manifest-Version: 1.0\n", {
                "src-custom/com/acme/model/utils/messages.properties": "K=V\n",
                "src-custom/com/acme/model/utils/Messages.java": "class Messages{}",
                "src/com/acme/model/data.txt": "data",
                "src/com/acme/model/Code.java": "class Code{}"})
            with redirect_stdout(io.StringIO()):
                buildmod.jar_plugins(ws, dist, "1.0.0")
            jar = dist / "design" / "plugins" / "p.model.one_1.0.0.jar"
            with zipfile.ZipFile(jar) as zf:
                names = zf.namelist()
            self.assertIn("com/acme/model/utils/messages.properties", names)
            self.assertIn("com/acme/model/data.txt", names)
            self.assertFalse(any(n.endswith(".java") for n in names))

    def test_copy_features_kinds_and_junk_removal(self):
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td) / "ws"
            dist = Path(td) / "dist"
            design = self.make_project(ws, "p.design.feature", None,
                                       {".project": "x", "build.properties": "x", "f.txt": "f"})
            (design / ".settings").mkdir()
            (design / ".settings" / "prefs").write_text("x")
            self.make_project(ws, "p.runtime.feature", None, {"f.txt": "f"})
            self.make_project(ws, "p.model.feature", None, {"f.txt": "f"})
            self.make_project(ws, "p.runtime.one", None, {"f.txt": "f"})
            stale = dist / "design" / "features" / "p.design.feature"
            stale.mkdir(parents=True)
            (stale / "stale.txt").write_text("old")
            with redirect_stdout(io.StringIO()):
                buildmod.copy_features(ws, dist, "1.0.0")
            copied = dist / "design" / "features" / "p.design.feature"
            self.assertTrue((copied / "f.txt").is_file())
            self.assertFalse((copied / "stale.txt").exists())
            self.assertFalse((copied / ".project").exists())
            self.assertFalse((copied / "build.properties").exists())
            self.assertFalse((copied / ".settings").exists())
            self.assertTrue((dist / "runtime" / "features" / "p.runtime.feature" / "f.txt").is_file())
            self.assertTrue((dist / "runtime" / "features" / "p.model.feature" / "f.txt").is_file())
            self.assertTrue((dist / "design" / "features" / "p.model.feature" / "f.txt").is_file())
            self.assertFalse((dist / "runtime" / "features" / "p.runtime.one").exists())


class RunP2Test(unittest.TestCase):
    def completed(self, code, stdout="", stderr=""):
        return subprocess.CompletedProcess(["java"], code, stdout, stderr)

    def test_success_filters_progress_lines(self):
        out = ("Installing com.example 1.0.0.\nnoise line\nOperation completed successfully.\n"
               "Uninstalling old.\nGenerating metadata.\n")
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": td}), \
                mock.patch.object(buildmod.subprocess, "run",
                                  return_value=self.completed(0, out)) as run, \
                redirect_stdout(io.StringIO()) as captured:
            buildmod._run_p2(["java", "-jar", "x"], "install")
        text = captured.getvalue()
        self.assertIn("Installing com.example", text)
        self.assertIn("Operation completed", text)
        self.assertNotIn("noise line", text)
        run.assert_called_once()

    def test_success_with_errors_writes_log_and_notes_it(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": td}), \
                    mock.patch.object(buildmod.subprocess, "run",
                                      return_value=self.completed(
                                          0, "There were errors during operation.\n")), \
                    redirect_stdout(io.StringIO()) as captured:
                buildmod._run_p2(["java"], "install")
            log = Path(td) / "palettekit-p2-install.log"
            self.assertTrue(log.is_file())
            self.assertIn("p2 reported errors/warnings", captured.getvalue())

    def test_success_with_errors_and_unwritable_log(self):
        with tempfile.TemporaryDirectory() as td:
            blocker = Path(td) / "afile"
            blocker.write_text("x")
            with mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": str(blocker)}), \
                    mock.patch.object(buildmod.subprocess, "run",
                                      return_value=self.completed(0, "There were errors\n")), \
                    redirect_stdout(io.StringIO()) as captured:
                buildmod._run_p2(["java"], "install")
            self.assertIn("unrelated OSGi startup warnings", captured.getvalue())

    def test_failure_raises_and_truncates_output_but_logs_all(self):
        noisy = "x" * 5000 + "TAIL-MARKER"
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": td}), \
                    mock.patch.object(buildmod.subprocess, "run",
                                      return_value=self.completed(3, noisy, "")), \
                    redirect_stdout(io.StringIO()) as captured, \
                    self.assertRaises(subprocess.CalledProcessError) as ctx:
                buildmod._run_p2(["java", "-jar", "l"], "publish")
            self.assertEqual(ctx.exception.returncode, 3)
            text = captured.getvalue()
            self.assertIn("p2 publish failed (full log:", text)
            self.assertIn("TAIL-MARKER", text)
            self.assertLess(len(text), 4500)
            self.assertIn("TAIL-MARKER", (Path(td) / "palettekit-p2-publish.log").read_text())

    def test_failure_with_unwritable_log_still_raises(self):
        with tempfile.TemporaryDirectory() as td:
            blocker = Path(td) / "afile"
            blocker.write_text("x")
            with mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": str(blocker)}), \
                    mock.patch.object(buildmod.subprocess, "run",
                                      return_value=self.completed(2, "boom out", "")), \
                    redirect_stdout(io.StringIO()) as captured, \
                    self.assertRaises(subprocess.CalledProcessError):
                buildmod._run_p2(["java"], "install")
            self.assertIn("p2 install failed\n", captured.getvalue() + "\n")
            self.assertNotIn("full log", captured.getvalue())


class PublishP2Test(unittest.TestCase):
    def test_publish_p2_builds_publisher_argv_and_recreates_repo(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dist = root / "dist"
            (dist / "design").mkdir(parents=True)
            repo = dist / "p2repos"
            repo.mkdir()
            (repo / "stale.txt").write_text("old")
            seen = []
            paths = {"java": Path("java"), "studio": Path("studio")}
            with mock.patch.object(buildmod, "_bw_paths", lambda home: paths), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod, "_run_p2", lambda cmd, label: seen.append((cmd, label))), \
                    redirect_stdout(io.StringIO()):
                result = buildmod.publish_p2(dist, Path("bw"))
            self.assertEqual(result, (dist / "p2repos").resolve())
            self.assertFalse((repo / "stale.txt").exists())
            cmd, label = seen[0]
            self.assertEqual(label, "publish")
            self.assertIn("org.eclipse.equinox.p2.publisher.FeaturesAndBundlesPublisher", cmd)
            self.assertEqual(cmd[cmd.index("-source") + 1], str((dist / "design").resolve()))
            self.assertIn("-append", cmd)
            repo_uri = (dist / "p2repos").resolve().as_uri()
            self.assertEqual(cmd[cmd.index("-metadataRepository") + 1], repo_uri)
            self.assertEqual(cmd[cmd.index("-artifactRepository") + 1], repo_uri)


class RequireLauncherPreflightTest(unittest.TestCase):
    def test_require_path(self):
        with tempfile.TemporaryDirectory() as td:
            existing = Path(td) / "here"
            existing.write_text("")
            self.assertEqual(buildmod._require_path(existing, "thing"), existing)
            with self.assertRaises(SystemExit) as ctx:
                buildmod._require_path(Path(td) / "gone", "bundled JRE java")
            self.assertIn("missing bundled JRE java", str(ctx.exception))

    def test_p2_launcher_missing_plugins_and_empty(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(SystemExit) as ctx:
                buildmod._p2_launcher({"p2dir": root / "nop"})
            self.assertIn("missing p2 director plugins directory", str(ctx.exception))
            plugins = root / "plugins"
            plugins.mkdir()
            with self.assertRaises(SystemExit) as ctx:
                buildmod._p2_launcher({"p2dir": root})
            self.assertIn("missing p2 director launcher", str(ctx.exception))

    def test_p2_launcher_picks_newest_sorted(self):
        with tempfile.TemporaryDirectory() as td:
            plugins = Path(td) / "plugins"
            plugins.mkdir()
            for name in ("org.eclipse.equinox.launcher_1.0.0.jar",
                         "org.eclipse.equinox.launcher_2.0.0.jar",
                         "other.jar"):
                (plugins / name).write_text("")
            chosen = buildmod._p2_launcher({"p2dir": Path(td)})
            self.assertTrue(str(chosen).endswith("launcher_2.0.0.jar"))

    def test_preflight_success_and_each_missing_piece(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home = fake_bw_home(root)
            paths = buildmod._preflight_build(home)
            self.assertTrue(paths["java"].is_file())
            # missing BW installation entirely
            empty = root / "empty"
            empty.mkdir()
            with self.assertRaises(SystemExit):
                buildmod._preflight_build(empty)
            # BW present but java missing
            no_java = fake_bw_home(root / "case2", java=False)
            with self.assertRaises(SystemExit) as ctx:
                buildmod._preflight_build(no_java)
            self.assertIn("java", str(ctx.exception))
            # javac missing
            no_javac = fake_bw_home(root / "case3", javac=False)
            with self.assertRaises(SystemExit) as ctx:
                buildmod._preflight_build(no_javac)
            self.assertIn("javac", str(ctx.exception))
            # launcher missing
            no_launcher = fake_bw_home(root / "case4", launcher=False)
            with self.assertRaises(SystemExit) as ctx:
                buildmod._preflight_build(no_launcher)
            self.assertIn("p2 director", str(ctx.exception))


class AssembleTest(unittest.TestCase):
    def make_dist(self, root):
        dist = root / "dist"
        for part in ("design", "runtime", "p2repos"):
            target = dist / part
            target.mkdir(parents=True)
            (target / "marker.txt").write_text(part)
        workspace = root / "ws"
        workspace.mkdir()
        (workspace / "proj.txt").write_text("ws")
        return dist, workspace

    def test_assemble_without_demo_app(self):
        descriptor = load(DEMO)
        descriptor.demo_app_dir = None
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dist, workspace = self.make_dist(root)
            with redirect_stdout(io.StringIO()):
                palette = buildmod.assemble(dist, workspace, "1.0.0", descriptor)
            self.assertEqual(palette, dist / "palette" / "1.0.0")
            ini = (palette / "lib" / "bwextension.ini").read_text()
            self.assertIn(f"product.name={descriptor.palette.display_name}", ini)
            self.assertIn("product.version=1.0.0", ini)
            self.assertIn("DemoTools", (palette / "palette.yaml").read_text())
            self.assertIn(descriptor.palette.display_name, (palette / "README.md").read_text())
            self.assertTrue((palette / "hotfix" / "runtime" / "plugins").is_dir())
            self.assertTrue((dist / "demo" / "studio-projects" / "proj.txt").is_file())
            self.assertFalse((dist / "demo" / "bw-app").exists())
            archive = dist / "DemoTools-1.0.0.zip"
            self.assertTrue(archive.is_file())
            with zipfile.ZipFile(archive) as zf:
                names = zf.namelist()
            self.assertTrue(any(n.endswith("palette/lib/bwextension.ini") for n in names))
            self.assertTrue(any(n.endswith("demo/studio-projects/proj.txt") for n in names))

    def test_assemble_with_demo_app_and_rerun_replaces(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dist, workspace = self.make_dist(root)
            demo_app = root / "bwapp"
            (demo_app / "Processes").mkdir(parents=True)
            (demo_app / "Processes" / "Main.bwp").write_text("<x/>")
            descriptor.demo_app_dir = demo_app
            with redirect_stdout(io.StringIO()):
                buildmod.assemble(dist, workspace, "1.0.0", descriptor)
                buildmod.assemble(dist, workspace, "1.0.0", descriptor)  # replaces cleanly
            self.assertTrue((dist / "demo" / "bw-app" / "Processes" / "Main.bwp").is_file())
            self.assertTrue((dist / "palette" / "1.0.0" / "design" / "marker.txt").is_file())

    def test_demo_readme_mentions_palette_and_activity(self):
        descriptor = load(DEMO)
        text = buildmod._demo_readme(descriptor)
        self.assertIn(descriptor.palette.display_name, text)
        self.assertIn(descriptor.palette.version, text)
        self.assertIn(descriptor.activity.name, text)


MULTI_DESCRIPTOR = """\
palette:
  name: Multi
  displayName: Multi Palette
  package: com.example.multi
  namespace: http://ns.example.com/multi
  version: 2.0.0
  provider: Example
activities:
  - name: Alpha
    kind: sync
    input: [{name: a, type: string}]
    output: [{name: b, type: string}]
  - name: Beta
    kind: sync
    input: [{name: a, type: string}]
    output: [{name: b, type: string}]
"""

SR_DESCRIPTOR = """\
palette:
  name: WithSr
  displayName: With SR
  package: com.example.withsr
  namespace: http://ns.example.com/withsr
  version: 1.0.0
  provider: Example
sharedResources:
  - name: Client
    displayName: Client
    fields:
      - {name: url, type: string, label: URL}
activities:
  - name: Query
    kind: sync
    resource: Client
    input: [{name: q, type: string}]
    output: [{name: r, type: string}]
"""


class BuildOrchestrationTest(unittest.TestCase):
    def run_build(self, descriptor, out, **kwargs):
        calls = {}

        def fake_generate(desc, workspace, staging):
            calls["generate"] = (desc, workspace)
            _seed_workspace(workspace)

        def fake_render(desc, workspace):
            calls["render"] = (desc, workspace)
            _seed_workspace(workspace)

        def _seed_workspace(workspace):
            (workspace / "p.runtime").mkdir(parents=True, exist_ok=True)
            (workspace / "p.runtime" / "f.txt").write_text("1.0.0.qualifier")

        def fake_assemble(dist, workspace, version, desc, include_docs=True):
            calls["assemble"] = (dist, workspace, version, include_docs)
            palette = dist / "palette" / version
            palette.mkdir(parents=True, exist_ok=True)
            return palette

        patches = [
            mock.patch.object(buildmod, "_preflight_build", return_value={}),
            mock.patch.object(buildmod, "render", fake_render),
            mock.patch("palettekit.sdk_generator.generate", fake_generate),
            mock.patch.object(buildmod, "warn_orphan_logic"),
            mock.patch.object(buildmod, "verify_workspace", lambda ws: calls.update(verify=ws)),
            mock.patch.object(buildmod, "run_emf_codegen",
                              lambda ws, bw, work, jobs=None: calls.update(codegen=(ws, jobs))),
            mock.patch.object(buildmod, "compile_projects",
                              lambda ws, bw, work, jobs=None, logic_dir=None:
                              calls.update(compile=(jobs, logic_dir))),
            mock.patch.object(buildmod, "jar_plugins", lambda *a: calls.update(jar=True)),
            mock.patch.object(buildmod, "copy_features", lambda *a: calls.update(features=True)),
            mock.patch.object(buildmod, "publish_p2", lambda *a: calls.update(publish=True)),
            mock.patch.object(buildmod, "assemble", fake_assemble),
            mock.patch.object(buildmod, "verify_palette", lambda p: calls.update(verified=p)),
        ]
        for patch in patches:
            patch.start()
        self.addCleanup(lambda: [p.stop() for p in patches])
        with redirect_stdout(io.StringIO()):
            palette = buildmod.build(descriptor, Path("bw"), out, **kwargs)
        return palette, calls

    def test_build_single_activity_end_to_end_wiring(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            palette, calls = self.run_build(descriptor, out, emf_codegen=False, jobs=3)
            self.assertEqual(palette, out / "dist" / "palette" / "1.0.0")
            self.assertIn("render", calls)
            self.assertNotIn("generate", calls)
            self.assertNotIn("codegen", calls)  # emf_codegen=False
            self.assertEqual(calls["compile"][0], 3)
            self.assertEqual(calls["compile"][1],
                             (descriptor.source.parent / "logic").resolve())
            self.assertTrue(calls["jar"])
            self.assertTrue(calls["features"])
            self.assertTrue(calls["publish"])
            self.assertTrue(calls["verified"])
            manifest = json.loads((out / "dist" / "build-manifest.json").read_text())
            self.assertEqual(manifest["name"], "DemoTools")
            self.assertEqual(manifest["activities"], ["PriceOrder"])
            self.assertEqual(manifest["projects"],
                             ["com.acme.bw.demotools.palette.demotools.help", "p.runtime"])
            self.assertEqual(manifest["version"], "1.0.0")
            # finalize_versions ran for real on the rendered workspace
            self.assertNotIn(".qualifier", (out / "workspace" / "p.runtime" / "f.txt").read_text())

    def test_build_multi_activity_uses_sdk_generator(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc_path = root / "palette.yaml"
            desc_path.write_text(MULTI_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc_path)
            _palette, calls = self.run_build(descriptor, root / "out", emf_codegen=True)
            self.assertIn("generate", calls)
            self.assertIn("codegen", calls)
            self.assertEqual(calls["codegen"][1], min(4, os.cpu_count() or 2))

    def test_build_with_shared_resources_reports_generated_projects(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc_path = root / "palette.yaml"
            desc_path.write_text(SR_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc_path)
            with mock.patch("palettekit.sharedresource_generator.generate_shared_resources",
                            return_value=[Path("a"), Path("b")]) as gen:
                _palette, _calls = self.run_build(descriptor, root / "out", emf_codegen=False)
            gen.assert_called_once_with(descriptor, root / "out" / "workspace")

    def test_build_cleans_previous_dist_and_work(self):
        descriptor = load(DEMO)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            (out / "dist").mkdir(parents=True)
            (out / "dist" / "stale.txt").write_text("old")
            (out / ".work").mkdir()
            (out / ".work" / "stale.txt").write_text("old")
            self.run_build(descriptor, out, emf_codegen=False)
            self.assertFalse((out / "dist" / "stale.txt").exists())
            self.assertFalse((out / ".work" / "stale.txt").exists())


class WrapperDelegationTest(unittest.TestCase):
    def test_build_wrappers_delegate_to_install_module(self):
        import palettekit.install as installmod

        with mock.patch.object(installmod, "_installed_iu_ids", return_value={"a"}) as ids, \
                mock.patch.object(installmod, "_p2_ius", return_value="ius") as ius, \
                mock.patch.object(installmod, "_p2_uninstall") as pun, \
                mock.patch.object(installmod, "uninstall", return_value="un") as un, \
                mock.patch.object(installmod, "_refresh_studio_launch") as refresh, \
                mock.patch.object(installmod, "install", return_value="in") as inst, \
                mock.patch.object(installmod, "repair", return_value={"status": "ok"}) as rep:
            self.assertEqual(buildmod._installed_iu_ids(Path("bw")), {"a"})
            self.assertEqual(buildmod._p2_ius("d"), "ius")
            buildmod._p2_uninstall("d", Path("bw"))
            self.assertEqual(buildmod.uninstall("d"), "un")
            buildmod._refresh_studio_launch(Path("bw"))
            self.assertEqual(buildmod.install("d"), "in")
            self.assertEqual(buildmod.repair("d"), {"status": "ok"})
        ids.assert_called_once()
        ius.assert_called_once()
        pun.assert_called_once()
        un.assert_called_once()
        refresh.assert_called_once()
        inst.assert_called_once()
        rep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
