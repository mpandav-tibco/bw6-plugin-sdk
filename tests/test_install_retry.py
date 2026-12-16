"""Transient Windows lock retry tests for the palette install swaps.

The real failures being simulated are ``PermissionError`` (WinError 5/32)
from an indexer/antivirus handle on a freshly written palette directory
during ``tmp -> dst`` / backup renames. All tests are platform-independent:
they patch ``os.replace`` (which ``Path.replace`` delegates to) with a
counting flaky replacement and patch out ``time.sleep`` so no real waiting
or real file-lock behaviour is involved.
"""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import fsutil
from palettekit import install as installmod


def _palette(root: Path, marker: str) -> Path:
    palette = root / "src"
    (palette / "lib").mkdir(parents=True)
    (palette / "lib" / "marker.txt").write_text(marker)
    return palette


def _dst(root: Path, marker: str) -> Path:
    dst = root / "palettes" / "demo" / "1.0.0"
    (dst / "lib").mkdir(parents=True)
    (dst / "lib" / "marker.txt").write_text(marker)
    return dst


class CopyPaletteRetryTest(unittest.TestCase):
    def test_transient_error_on_tmp_to_dst_replace_retries_and_installs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _palette(root, "v2")
            dst = _dst(root, "v1")
            tmp_dst = dst.with_name(dst.name + ".tmp")
            real_replace = os.replace
            calls = {"n": 0}

            def flaky(src_path, dst_path):
                if Path(src_path).name.endswith(".tmp"):
                    calls["n"] += 1
                    if calls["n"] <= 2:
                        raise PermissionError(5, "Access is denied", str(src_path))
                return real_replace(src_path, dst_path)

            with mock.patch("palettekit.fsutil.os.replace", flaky), \
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    redirect_stdout(io.StringIO()):
                backup = installmod._copy_palette(src, dst)

            self.assertEqual(calls["n"], 3)
            self.assertEqual((dst / "lib" / "marker.txt").read_text(), "v2")
            self.assertFalse(tmp_dst.exists())
            self.assertIsNotNone(backup)
            self.assertEqual((backup / "lib" / "marker.txt").read_text(), "v1")

    def test_persistent_error_on_tmp_to_dst_replace_reraises_and_restores_backup(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _palette(root, "v2")
            dst = _dst(root, "v1")
            tmp_dst = dst.with_name(dst.name + ".tmp")
            backup = dst.with_name(dst.name + ".bak")
            real_replace = os.replace
            calls = {"n": 0}

            def locked(src_path, dst_path):
                if Path(src_path).name.endswith(".tmp"):
                    calls["n"] += 1
                    raise PermissionError(5, "still locked", str(src_path))
                return real_replace(src_path, dst_path)

            with mock.patch("palettekit.fsutil.os.replace", locked), \
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    redirect_stdout(io.StringIO()), \
                    self.assertRaises(PermissionError) as ctx:
                installmod._copy_palette(src, dst)

            # The original PermissionError survives (after the retry budget),
            # the backup was restored and the staging copy was cleaned up.
            self.assertIn("still locked", str(ctx.exception))
            self.assertGreater(calls["n"], 1)
            self.assertEqual((dst / "lib" / "marker.txt").read_text(), "v1")
            self.assertFalse(backup.exists())
            self.assertFalse(tmp_dst.exists())

    def test_transient_error_during_backup_rename_then_swap_works(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = _palette(root, "v2")
            dst = _dst(root, "v1")
            real_replace = os.replace
            calls = {"n": 0}

            def flaky_backup(src_path, dst_path):
                # Only trip on the dst -> .bak backup rename.
                if Path(src_path) == dst and Path(dst_path).name.endswith(".bak"):
                    calls["n"] += 1
                    if calls["n"] <= 2:
                        raise PermissionError(5, "Access is denied", str(src_path))
                return real_replace(src_path, dst_path)

            with mock.patch("palettekit.fsutil.os.replace", flaky_backup), \
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    redirect_stdout(io.StringIO()):
                backup = installmod._copy_palette(src, dst)

            self.assertEqual(calls["n"], 3)
            self.assertEqual((dst / "lib" / "marker.txt").read_text(), "v2")
            self.assertIsNotNone(backup)
            self.assertEqual((backup / "lib" / "marker.txt").read_text(), "v1")


class ReplacePathTest(unittest.TestCase):
    def test_replace_path_overwrites_existing_file_after_transient_error(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "new.link.tmp"
            dst = root / "palette.link"
            src.write_text("new")
            dst.write_text("old")
            real_replace = os.replace
            calls = {"n": 0}

            def flaky(src_path, dst_path):
                calls["n"] += 1
                if calls["n"] <= 2:
                    raise PermissionError(5, "Access is denied", str(src_path))
                return real_replace(src_path, dst_path)

            with mock.patch("palettekit.fsutil.os.replace", flaky), \
                    mock.patch("palettekit.fsutil.time.sleep"):
                fsutil.replace_path(src, dst)

            self.assertEqual(calls["n"], 3)
            self.assertEqual(dst.read_text(), "new")
            self.assertFalse(src.exists())

    def test_replace_path_persistent_error_reraises_original(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "a.txt"
            dst = root / "b.txt"
            src.write_text("x")
            with mock.patch("palettekit.fsutil.os.replace",
                            side_effect=PermissionError(5, "still locked")), \
                    mock.patch("palettekit.fsutil.time.sleep"), \
                    self.assertRaises(PermissionError) as ctx:
                fsutil.replace_path(src, dst)
            self.assertIn("still locked", str(ctx.exception))
            self.assertTrue(src.exists())
            self.assertFalse(dst.exists())


if __name__ == "__main__":
    unittest.main()
