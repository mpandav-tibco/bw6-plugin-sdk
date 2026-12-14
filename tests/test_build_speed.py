"""Build speed: narrowed javac classpaths, learned widenings, private codegen config."""

import json
import os
import subprocess
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit import javac_classpath as jc
from palettekit.errors import BuildError


def _jar(path: Path, *classes: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
        for name in classes:
            zf.writestr(name, b"\xca\xfe\xba\xbe")
    return str(path)


class SourcePackagesTest(unittest.TestCase):
    def test_collects_imports_wildcards_static_and_inline_names(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "A.java"
            src.write_text(
                "package p;\n"
                "import org.genxdm.Model;\n"
                "import org.genxdm.io.*;\n"
                "import static com.acme.Util.helper;\n"
                "import java.util.List;\n"
                "class A { org.eclipse.emf.ecore.EObject o; }\n")
            names = jc.source_packages([src])
            self.assertIn("org.genxdm.Model", names)
            self.assertIn("org.genxdm.io", names)
            self.assertIn("com.acme.Util.helper", names)
            self.assertIn("org.eclipse.emf.ecore", names)     # inline fully qualified name

    def test_unreadable_file_is_ignored(self):
        self.assertEqual(jc.source_packages([Path("/does/not/exist.java")]), set())


class IndexAndSelectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.entries = [
            _jar(root / "hotfix" / "com.x.api_2.0.0.jar", "com/x/api/Api.class"),
            _jar(root / "base" / "com.x.api_1.0.0.jar", "com/x/api/Api.class"),   # older copy
            _jar(root / "base" / "com.x.util_1.0.0.jar", "com/x/util/Util.class", "com/x/util/sub/Deep.class"),
            _jar(root / "base" / "other.lib_3.0.0.jar", "other/Lib.class"),
        ]
        folder = root / "exploded"
        (folder / "org" / "genxdm").mkdir(parents=True)
        (folder / "org" / "genxdm" / "Model.class").write_bytes(b"x")
        self.entries.append(str(folder))
        self.index = jc.build_index(self.entries)
        self.sel = jc.Selector(self.entries, self.index, identity=buildmod._entry_identity)

    def tearDown(self):
        self.tmp.cleanup()

    def test_index_maps_packages_for_jars_and_folders(self):
        self.assertEqual(self.index["com.x.api"], [0, 1])
        self.assertEqual(self.index["com.x.util.sub"], [2])
        self.assertEqual(self.index["org.genxdm"], [4])
        self.assertNotIn("META-INF", self.index)

    def test_resolve_finds_the_longest_known_package(self):
        self.assertEqual(self.sel.resolve("com.x.util.Util"), "com.x.util")
        self.assertEqual(self.sel.resolve("com.x.util.sub.Deep.Inner"), "com.x.util.sub")
        self.assertEqual(self.sel.resolve("org.genxdm"), "org.genxdm")
        self.assertIsNone(self.sel.resolve("java.util.List"))

    def test_only_the_newest_copy_of_a_bundle_is_taken(self):
        chosen = self.sel.initial(["com.x.api.Api"])
        self.assertEqual(chosen, {0})          # hotfix copy, not the older one at index 1

    def test_classpath_keeps_the_original_order(self):
        chosen = self.sel.initial(["other.Lib", "com.x.api.Api", "org.genxdm.Model"])
        self.assertEqual(self.sel.classpath(chosen),
                         [self.entries[0], self.entries[3], self.entries[4]])

    def test_add_reports_only_new_entries(self):
        chosen = self.sel.initial(["com.x.api.Api"])
        self.assertEqual(self.sel.add(chosen, ["com.x.api.Api"]), set())
        self.assertEqual(self.sel.add(chosen, ["com.x.util.Util"]), {2})

    def test_missing_names_are_read_from_javac_diagnostics(self):
        out = (
            "A.java:22: error: cannot access AbstractPropertySection\n"
            "  class file for org.eclipse.ui.views.properties.tabbed.AbstractPropertySection not found\n"
            "B.java:3: error: package com.x.util does not exist\n")
        names = self.sel.missing_from_errors(out)
        self.assertIn("org.eclipse.ui.views.properties.tabbed.AbstractPropertySection", names)
        self.assertIn("com.x.util", names)


class CompileProjectsTest(unittest.TestCase):
    """compile_projects with javac replaced by a fake, to test selection and fallback."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.cache = root / "cache"
        self.workspace = root / "ws"
        self.work = root / "work"
        self.work.mkdir()
        jars = root / "jars"
        self.entries = [
            _jar(jars / "need.a_1.0.0.jar", "need/a/A.class"),
            _jar(jars / "super.b_1.0.0.jar", "super/b/B.class"),     # only reachable via an error
            _jar(jars / "noise.c_1.0.0.jar", "noise/c/C.class"),
        ]
        for name in ("p.model.one", "p.design.one", "p.sharedresource.s.model", "p.model.two"):
            (self.workspace / name / "src").mkdir(parents=True)
            (self.workspace / name / "src" / "X.java").write_text("import need.a.A;\nclass X {}\n")
        self.calls = []
        self.lock = threading.Lock()
        self.patches = [
            mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(self.cache)}),
            mock.patch.object(buildmod, "_bw_paths", lambda home: {"javac": Path("javac")}),
            mock.patch.object(buildmod, "_classpath", lambda home: list(self.entries)),
            mock.patch.object(buildmod, "_classpath_stamp", lambda home: ("t",)),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def _fake_javac(self, behaviour):
        def run(javac, work, project, sources, classpath):
            with self.lock:
                self.calls.append((project.name, list(classpath)))
            return behaviour(project, classpath)
        return mock.patch.object(buildmod, "_run_javac", run)

    @staticmethod
    def _ok():
        return subprocess.CompletedProcess([], 0, "", "")

    def test_each_project_gets_only_the_jars_it_imports(self):
        with self._fake_javac(lambda p, cp: self._ok()):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        for _name, cp in self.calls:
            self.assertTrue(any(c.endswith("need.a_1.0.0.jar") for c in cp))
            self.assertFalse(any("noise.c" in c for c in cp))
        # upstream project outputs are always on the classpath of later projects
        design = next(cp for name, cp in self.calls if name == "p.design.one")
        self.assertTrue(any(c.endswith("p.model.one") for c in design))

    def test_error_widens_the_classpath_and_is_remembered(self):
        def behaviour(project, cp):
            if any("super.b" in c for c in cp):
                return self._ok()
            return subprocess.CompletedProcess(
                [], 1, "", "X.java:1: error: cannot access Y\n  class file for super.b.B not found\n")
        with self._fake_javac(behaviour):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        learned = json.loads(next(self.cache.glob("learned-classpath-*.json")).read_text())
        self.assertIn("super.b.B", learned["model"])
        # the next build starts with the remembered widening: one javac call per project
        self.calls.clear()
        with self._fake_javac(behaviour):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        per_project = {}
        for name, _ in self.calls:
            per_project[name] = per_project.get(name, 0) + 1
        self.assertTrue(all(n == 1 for n in per_project.values()), per_project)

    def test_falls_back_to_the_full_classpath_when_widening_does_not_help(self):
        def behaviour(project, cp):
            if len([c for c in cp if c.endswith(".jar")]) == len(self.entries):
                return self._ok()
            return subprocess.CompletedProcess([], 1, "", "X.java:1: error: cannot find symbol\n")
        with self._fake_javac(behaviour):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertTrue(self.calls)
        last_by_project = {}
        for name, cp in self.calls:
            last_by_project[name] = cp
        for cp in last_by_project.values():
            self.assertTrue(all(e in cp for e in self.entries))

    def test_real_compile_error_is_raised_with_the_javac_output(self):
        bad = subprocess.CompletedProcess([], 1, "", "X.java:1: error: ';' expected\n")
        with self._fake_javac(lambda p, cp: bad), \
                mock.patch("sys.stderr") as err:
            with self.assertRaises(BuildError):
                buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        self.assertTrue(err.write.called)

    def test_environment_switch_uses_the_full_classpath(self):
        with mock.patch.dict(os.environ, {"PALETTEKIT_FULL_CLASSPATH": "1"}), \
                self._fake_javac(lambda p, cp: self._ok()):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work)
        for _name, cp in self.calls:
            self.assertTrue(all(e in cp for e in self.entries))

    def test_shared_resource_projects_compile_before_siblings_and_siblings_in_parallel(self):
        order = []

        def behaviour(project, cp):
            order.append(project.name)
            return self._ok()
        with self._fake_javac(behaviour):
            buildmod.compile_projects(self.workspace, Path("bw"), self.work, jobs=4)
        self.assertLess(order.index("p.sharedresource.s.model"), order.index("p.model.one"))
        self.assertLess(order.index("p.model.two"), order.index("p.design.one"))


class CodegenLaunchTest(unittest.TestCase):
    def test_extended_length_prefix_is_removed(self):
        strip = buildmod._strip_extended_prefix
        self.assertEqual(strip("\\\\?\\C:\\a\\b"), "C:\\a\\b")
        self.assertEqual(strip("\\\\?\\UNC\\srv\\share\\x"), "\\\\srv\\share\\x")
        self.assertEqual(strip("C:\\plain"), "C:\\plain")
        self.assertEqual(strip("/posix/path"), "/posix/path")

    def test_launch_uses_a_private_configuration_and_never_the_studio_one(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            workspace = root / "ws"
            model = workspace / "p.model.one"
            (model / "model").mkdir(parents=True)
            (model / "model" / "a.genmodel").write_text("<x/>")
            (model / "model" / "a.ecore").write_text("<y/>")
            studio = root / "studio"
            (studio / "configuration").mkdir(parents=True)
            seen = []

            def fake_run(cmd, **kwargs):
                seen.append(cmd)
                target = Path(cmd[cmd.index("-model") + 2])
                (target / "src" / "p").mkdir(parents=True)
                (target / "src" / "p" / "G.java").write_text("class G {}")
                return subprocess.CompletedProcess(cmd, 0, "", "")

            paths = {"java": Path("java"), "studio": studio}
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(root / "cache")}), \
                    mock.patch.object(buildmod, "_bw_paths", lambda home: paths), \
                    mock.patch.object(buildmod, "_p2_launcher", lambda p: Path("launcher.jar")), \
                    mock.patch.object(buildmod.subprocess, "run", fake_run):
                work = root / "work"
                work.mkdir()
                buildmod.run_emf_codegen(workspace, Path("bw"), work, jobs=2)

            self.assertEqual(len(seen), 1)
            cmd = seen[0]
            configuration = cmd[cmd.index("-configuration") + 1]
            self.assertNotEqual(Path(configuration), studio / "configuration")
            self.assertIn(str(work), configuration)
            self.assertTrue(any(a.startswith("-Dosgi.sharedConfiguration.area=file:") for a in cmd))
            self.assertTrue((model / "src" / "p" / "G.java").is_file())
            for arg in cmd:
                self.assertFalse(str(arg).startswith("\\\\?\\"), arg)


if __name__ == "__main__":
    unittest.main()
