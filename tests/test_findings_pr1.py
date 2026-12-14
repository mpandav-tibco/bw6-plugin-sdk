"""Regression tests for the Windows end-to-end validation findings."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit import descriptor as descmod
from palettekit import doctor, fsutil
from palettekit.bwinstall import link_location
from palettekit.descriptor_schema import unknown_keys


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")


class ClasspathOrderTest(unittest.TestCase):
    def test_jar_identity(self):
        name, ver = buildmod._jar_identity(
            Path("com.tibco.bw.sharedresource.runtime_6.2.3301.028.jar"))
        self.assertEqual(name, "com.tibco.bw.sharedresource.runtime")
        self.assertEqual(ver, (6, 2, 3301, 28))
        name, ver = buildmod._jar_identity(Path("org.eclipse.swt_3.124.200.v20231113-1355.jar"))
        self.assertEqual((name, ver), ("org.eclipse.swt", (3, 124, 200)))

    def test_highest_version_first_numeric_not_lexicographic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for n in ("a.b_6.2.3301.005.jar", "a.b_6.2.3301.028.jar", "a.b_6.2.3301.002.jar",
                      "c.d_6.9.0.jar", "c.d_6.10.0.jar"):
                _touch(root / n)
            names = [p.name for p in buildmod._ordered_jars(root)]
            self.assertEqual(names[:3], ["a.b_6.2.3301.028.jar", "a.b_6.2.3301.005.jar",
                                         "a.b_6.2.3301.002.jar"])
            self.assertEqual(names[3:], ["c.d_6.10.0.jar", "c.d_6.9.0.jar"])

    def test_classpath_puts_patched_hotfix_jar_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "tibco"
            hotfix = home / "bw" / "6.12" / "system" / "hotfix" / "shared"
            base = home / "bw" / "6.12" / "system" / "shared"
            for n in ("x.rt_1.0.5.jar", "x.rt_1.0.28.jar"):
                _touch(hotfix / n)
            _touch(base / "x.rt_1.0.2.jar")
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(Path(tmp) / "c")}):
                cp = [Path(p).name for p in buildmod._classpath(home)]
            self.assertEqual(cp[:3], ["x.rt_1.0.28.jar", "x.rt_1.0.5.jar", "x.rt_1.0.2.jar"])

    def test_stale_cache_from_old_scheme_is_not_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "tibco"
            (home / "bw" / "6.12" / "p2repos" / "plugins").mkdir(parents=True)
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            stamp = buildmod._classpath_stamp(home)
            self.assertEqual(stamp[0], buildmod._CLASSPATH_SCHEME)
            self.assertGreaterEqual(buildmod._CLASSPATH_SCHEME, 2)


class DoctorHelpersTest(unittest.TestCase):
    def test_link_location_variants(self):
        f = link_location
        self.assertEqual(f("file:///C:/tibco/bw/palettes/x/1.0.0/"), Path("C:/tibco/bw/palettes/x/1.0.0"))
        self.assertEqual(f("file:/opt/tibco/x"), Path("/opt/tibco/x"))
        self.assertEqual(f("file:///opt/tibco/x/"), Path("/opt/tibco/x"))
        self.assertEqual(f("file:///C:/Program%20Files/x"), Path("C:/Program Files/x"))
        self.assertEqual(f("/plain/path"), Path("/plain/path"))

    def test_find_executable_honours_windows_suffixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertIsNone(doctor._find_executable(d, "bwdesign"))
            _touch(d / "bwdesign.exe")
            self.assertEqual(doctor._find_executable(d, "bwdesign"), d / "bwdesign.exe")


class FsUtilTest(unittest.TestCase):
    def test_rename_retries_transient_permission_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "a", Path(tmp) / "b"
            src.mkdir()
            real = os.rename
            calls = {"n": 0}

            def flaky(a, b):
                calls["n"] += 1
                if calls["n"] < 3:
                    raise PermissionError(5, "Access is denied")
                return real(a, b)

            with mock.patch("palettekit.fsutil.os.rename", flaky), \
                    mock.patch("palettekit.fsutil.time.sleep"):
                fsutil.rename(src, dst)
            self.assertTrue(dst.is_dir())
            self.assertEqual(calls["n"], 3)

    def test_rename_falls_back_to_copy_for_a_locked_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "a", Path(tmp) / "b"
            (src / "sub").mkdir(parents=True)
            (src / "sub" / "f.txt").write_text("x")

            def locked(a, b):
                raise PermissionError(5, "Access is denied")

            with mock.patch("palettekit.fsutil.os.rename", locked), \
                    mock.patch("palettekit.fsutil.time.sleep"):
                fsutil.rename(src, dst)
            self.assertEqual((dst / "sub" / "f.txt").read_text(), "x")
            self.assertFalse(src.exists())

    def test_rename_gives_up_for_a_locked_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "f"
            src.write_text("x")
            with mock.patch("palettekit.fsutil.os.rename", side_effect=PermissionError), \
                    mock.patch("palettekit.fsutil.time.sleep"):
                with self.assertRaises(PermissionError):
                    fsutil.rename(src, Path(tmp) / "g")

    def test_rmtree_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "d"
            d.mkdir()
            real = fsutil.shutil.rmtree
            calls = {"n": 0}

            def flaky(p):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise PermissionError
                return real(p)

            with mock.patch("palettekit.fsutil.shutil.rmtree", flaky), \
                    mock.patch("palettekit.fsutil.time.sleep"):
                fsutil.rmtree(d)
            self.assertFalse(d.exists())


_BASE = """
palette: {name: X, displayName: X, package: com.a.x, namespace: "http://a/x", version: %s, provider: P}
activities:
  - {name: %s, input: [{name: %s, type: string}]}
"""


def _load(version="1.0.0", activity="A", field="f", package=None):
    text = _BASE % (version, activity, field)
    if package:
        text = text.replace("com.a.x", package)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "palette.yaml"
        p.write_text(text)
        return descmod.load(p)


class DescriptorValidationTest(unittest.TestCase):
    def test_valid_versions(self):
        for v in ("1", "1.0", "1.0.0", "1.2.3.qualifier", "2.0.0.202612141147"):
            self.assertEqual(_load(version=f'"{v}"').palette.version, v)

    def test_invalid_versions(self):
        for v in ("abc", "1.x.0", "1.0.0.", "v1.0.0", "1..0"):
            with self.assertRaises(ValueError, msg=v):
                _load(version=f'"{v}"')

    def test_java_reserved_words_rejected(self):
        for word in ("class", "int", "package", "new", "default", "true", "_"):
            with self.assertRaises(ValueError, msg=word):
                _load(activity=word)
            with self.assertRaises(ValueError, msg=word):
                _load(field=word)

    def test_reserved_word_in_package_segment(self):
        with self.assertRaises(ValueError):
            _load(package="com.int.x")

    def test_ordinary_names_still_accepted(self):
        d = _load(activity="Order", field="classification")
        self.assertEqual(d.activities[0].name, "Order")


class UnknownKeysTest(unittest.TestCase):
    def test_clean_descriptor_has_no_warnings(self):
        data = {"palette": {"name": "X", "package": "a.b"},
                "activities": [{"name": "A", "input": [{"name": "f", "type": "string"}]}]}
        self.assertEqual(unknown_keys(data), [])

    def test_typos_are_reported_with_path_and_suggestion(self):
        data = {"palette": {"name": "X", "pakage": "a.b"},
                "activities": [{"name": "A", "kind": "sync",
                                "input": [{"name": "f", "type": "string", "optionnal": True}],
                                "properties": [{"name": "p", "lable": "L"}]}]}
        out = unknown_keys(data)
        self.assertIn("palette/pakage: unknown key (did you mean 'package'?)", out)
        self.assertTrue(any("activities[0]/input[0]/optionnal" in w and "optional" in w for w in out), out)
        self.assertTrue(any("lable" in w and "label" in w for w in out), out)

    def test_nested_object_fields_are_checked(self):
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A", "input": [
                    {"name": "o", "type": "object", "fields": [{"name": "x", "tpye": "string"}]}]}]}
        self.assertTrue(any("fields[0]/tpye" in w for w in unknown_keys(data)))

    def test_all_shipped_examples_are_warning_free(self):
        import yaml
        root = Path(__file__).resolve().parent.parent / "examples"
        for path in sorted(root.glob("*/palette.yaml")):
            data = yaml.safe_load(path.read_text())
            self.assertEqual(unknown_keys(data), [], str(path))



class EngineSpawnTest(unittest.TestCase):
    def test_engine_keeps_stdin_open_so_gosh_does_not_stop(self):
        import sys
        import time

        from palettekit import engine

        # Child behaves like gosh: it exits as soon as stdin reaches EOF.
        child = [sys.executable, "-c", "import sys; sys.stdin.read(); print('eof')"]
        proc = engine._spawn_engine(child)
        try:
            time.sleep(0.5)
            self.assertIsNone(proc.poll(), "child exited: stdin was not held open")
        finally:
            engine._stop_process(proc)
        self.assertIsNotNone(proc.poll())


if __name__ == "__main__":
    unittest.main()
