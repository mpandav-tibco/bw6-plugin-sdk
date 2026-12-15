import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from palettekit import engine
from palettekit.build import _run_p2
from palettekit.engine_config import _add_palette_link_bundles
from palettekit.engine_discovery import discover_bw_projects
from palettekit.manifest import read_text as read_manifest_text
from palettekit.ui.server import validate_text


class ErrorReportingTest(unittest.TestCase):
    def test_unreadable_palette_link_warns_on_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            tibco_home = Path(tmp)
            links = tibco_home / "bw" / "ext" / "palettes"
            # A directory named *.link: read_text() fails, the link is skipped.
            (links / "bad.link").mkdir(parents=True)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                added = _add_palette_link_bundles(tibco_home, "bw", [], [])
            self.assertEqual(added, 0)
            self.assertIn("[palettekit] WARN: could not read palette link", stderr.getvalue())
            self.assertIn("bad.link", stderr.getvalue())

    def test_unreadable_manifest_marker_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            # MANIFEST.MF as a directory: read_text() raises OSError, which
            # the narrowed except ignores (not a confirmable BW project).
            (workspace / "proj" / "META-INF" / "MANIFEST.MF").mkdir(parents=True)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                projects = discover_bw_projects(workspace)
            self.assertEqual(projects, [])
            self.assertEqual(stderr.getvalue(), "")

    def test_failed_subprocess_with_check_false_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-c", "import sys; sys.stdout.write('boom\\n'); sys.exit(3)"]
            stdout = io.StringIO()
            with mock.patch.dict(os.environ, {"PALETTEKIT_LOG_DIR": tmp}), \
                    contextlib.redirect_stdout(stdout), \
                    self.assertRaises(subprocess.CalledProcessError) as ctx:
                _run_p2(cmd, "error-reporting-test")
            self.assertEqual(ctx.exception.returncode, 3)
            self.assertIn("boom", stdout.getvalue())
            log = Path(tmp) / "palettekit-p2-error-reporting-test.log"
            self.assertTrue(log.is_file())
            self.assertIn("boom", log.read_text())

    def test_jar_without_manifest_entry_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            jar = Path(tmp) / "empty.jar"
            with zipfile.ZipFile(jar, "w") as z:
                z.writestr("foo.txt", "hello")
            # KeyError from ZipFile.read is narrowed: no entry means no manifest text.
            self.assertEqual(read_manifest_text(jar), "")

    def test_validation_boundary_reports_exception_type(self):
        # load() raises AttributeError (not ValueError) for this malformed shape;
        # the validate_text boundary must report it instead of crashing.
        ok, error = validate_text("palette: hello\nactivities: [{name: A}]\n")
        self.assertFalse(ok)
        self.assertIn("AttributeError", error)
        self.assertIn("has no attribute", error)

    def test_stop_process_does_not_swallow_unexpected_errors(self):
        class FakeProc:
            stdin = None

            def poll(self):
                return None

            def terminate(self):
                pass

            def wait(self, timeout=None):
                raise RuntimeError("boom-wait")

        with self.assertRaises(RuntimeError) as ctx:
            engine._stop_process(FakeProc())
        self.assertIn("boom-wait", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
