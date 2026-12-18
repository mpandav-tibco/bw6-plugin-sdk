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


class LinkLocationEdgeCasesTest(unittest.TestCase):
    def test_hash_and_question_mark_are_path_characters(self):
        self.assertEqual(link_location("file:/C:/Users/me/proj#1/palette/"),
                         Path("C:/Users/me/proj#1/palette"))
        self.assertEqual(link_location("file:///opt/a?b/x"), Path("/opt/a?b/x"))

    def test_unc_host_is_kept(self):
        self.assertEqual(link_location("file://server/share/pal/1.0.0/").as_posix(),
                         "//server/share/pal/1.0.0")

    def test_encoded_hash_round_trips_from_as_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "proj#1"
            d.mkdir()
            self.assertEqual(link_location(d.resolve().as_uri() + "/"), d.resolve())


class SwtSelectionTest(unittest.TestCase):
    def test_newest_fragment_for_the_host_is_selected(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "tibco"
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            (home / "bw" / "6.12" / "p2repos" / "plugins").mkdir(parents=True)
            plug = home / "p2repos" / "r" / "plugins"
            for n in ("org.eclipse.swt.win32.win32.x86_64_3.100.0.jar",
                      "org.eclipse.swt.win32.win32.x86_64_3.124.200.jar",
                      "org.eclipse.swt.gtk.linux.x86_64_9.9.9.jar",
                      "org.eclipse.swt.cocoa.macosx.aarch64_9.9.9.jar"):
                _touch(plug / n)
            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(Path(tmp) / "c")}), \
                    mock.patch.object(buildmod.sys, "platform", "win32"):
                cp = [Path(p).name for p in buildmod._classpath(home)]
            swt = [n for n in cp if "swt.win32" in n]
            self.assertEqual(swt[0], "org.eclipse.swt.win32.win32.x86_64_3.124.200.jar")


class FsUtilTest(unittest.TestCase):
    def test_failed_copy_fallback_does_not_leave_two_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "a", Path(tmp) / "b"
            (src / "sub").mkdir(parents=True)
            (src / "sub" / "f.txt").write_text("x")
            real_rmtree = fsutil.rmtree

            def selective(path):
                if Path(path) == src:
                    raise PermissionError(5, "still locked")
                return real_rmtree(path)

            with mock.patch("palettekit.fsutil.os.rename", side_effect=PermissionError), \
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    mock.patch("palettekit.fsutil.rmtree", selective), \
                    self.assertRaises(PermissionError):
                fsutil.rename(src, dst)
            self.assertTrue(src.exists())
            self.assertFalse(dst.exists(), "partial copy must be cleaned up")

    def test_rmtree_removes_read_only_files(self):
        import stat
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "d"
            d.mkdir()
            f = d / "ro.txt"
            f.write_text("x")
            os.chmod(f, stat.S_IREAD)
            try:
                fsutil.rmtree(d)
            finally:
                if f.exists():
                    os.chmod(f, stat.S_IWRITE)
            self.assertFalse(d.exists())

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
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    self.assertRaises(PermissionError):
                fsutil.rename(src, Path(tmp) / "g")

    def test_rmtree_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "d"
            d.mkdir()
            real = fsutil.shutil.rmtree
            calls = {"n": 0}

            def flaky(p, **kw):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise PermissionError
                return real(p, **kw)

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

    def test_version_is_stripped_and_strictly_nested(self):
        self.assertEqual(_load(version='" 1.0.0 "').palette.version, "1.0.0")

    def test_invalid_versions(self):
        for v in ("abc", "1.x.0", "1.0.0.", "v1.0.0", "1..0", "1.x", "1.0.x", "1.2.beta", "1.0.0-SNAPSHOT"):
            with self.assertRaises(ValueError, msg=v):
                _load(version=f'"{v}"')

    def test_java_reserved_words_rejected(self):
        for word in ("class", "int", "package", "new", "default", "true", "_"):
            with self.assertRaises(ValueError, msg=word):
                _load(activity=word)
            # activity input fields only become XSD elements, which compile fine
            # (unquoted YAML turns true/false/null into non-strings, so skip them)
            if word not in ("true", "false", "null"):
                self.assertEqual(_load(field=word).activities[0].input[0].name, word)

    def test_reserved_words_rejected_where_they_become_java_members(self):
        import tempfile
        base = ("palette: {name: X, displayName: X, package: com.a.x, namespace: 'http://a/x', "
                "version: 1.0.0, provider: P}\n")
        cases = {
            "property": base + "activities:\n  - {name: A, properties: [{name: %s}]}\n",
            "sr field": base + "sharedResources:\n  - {name: R, fields: [{name: %s}]}\n"
                               "activities:\n  - {name: A}\n",
        }
        for label, template in cases.items():
            for word in ("class", "default", "package"):
                with tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / "palette.yaml"
                    p.write_text(template % word)
                    with self.assertRaises(ValueError, msg=f"{label} {word}"):
                        descmod.load(p)

    def test_capitalised_reserved_words_rejected_for_lowercased_names(self):
        # palette/activity/shared-resource names are lower-cased into package
        # segments, so "Default" would become the illegal package "default".
        for word in ("Default", "Switch", "Class", "New"):
            with self.assertRaises(ValueError, msg=word):
                _load(activity=word)
        with self.assertRaises(ValueError):
            descmod.load(self._write_palette_named("Package"))

    @staticmethod
    def _write_palette_named(name):
        import tempfile
        d = Path(tempfile.mkdtemp())
        p = d / "palette.yaml"
        p.write_text(_BASE.replace("name: X,", f"name: {name},", 1) % ("1.0.0", "A", "f"))
        return p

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

    def test_parser_aliases_are_not_flagged(self):
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A",
                                "properties": [{"name": "p", "visible_when": {"field": "a", "equals": "1"},
                                                 "showWhen": {"field": "a", "equals": "1"}}],
                                "input": [{"name": "f", "showWhen": {"field": "g", "equals": "x"},
                                            "enabled_when": {"field": "g", "equals": "x"}}]}]}
        self.assertEqual(unknown_keys(data), [])

    def test_every_key_the_parser_reads_is_known_to_the_schema(self):
        """Guards against parser/schema drift (a valid key flagged as unknown)."""
        import re

        from palettekit.descriptor_schema import ACCEPTED_ALIASES, descriptor_schema

        package_dir = Path(descmod.__file__).parent
        source = "\n".join(f.read_text(encoding="utf-8") for f in sorted(package_dir.glob("*.py")))
        read = set(re.findall(r"""\.get\(\s*['"](\w+)['"]""", source))
        read |= set(re.findall(r"""['"](\w+)['"]\s+in\s+(?:raw|item|data)\b""", source))
        read |= set(re.findall(r"""(?:raw|item|data)\[\s*['"](\w+)['"]\s*\]""", source))
        schema = descriptor_schema()
        known = set(ACCEPTED_ALIASES) | set(schema["properties"])
        for node in schema["$defs"].values():
            known |= set(node.get("properties", {}))
        # not descriptor vocabulary: YAML wrapper keys and internal lookups
        internal = {"activity", "sharedResource", "ref", "schemaVersion", "demo", "sharedResources",
                    "shared_resources", "activities", "palette", "appDir", "app_dir", "property",
                    "properties", "values", "name", "field"}
        missing = sorted(k for k in read - known - internal)
        self.assertEqual(missing, [], f"parser reads keys the schema does not define: {missing}")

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
