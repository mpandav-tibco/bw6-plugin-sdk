import tempfile
import unittest
from pathlib import Path

from palettekit.build import install
from palettekit.descriptor import load
from palettekit.install import uninstall

ROOT = Path(__file__).resolve().parent.parent


def fake_bw_home(tmp: Path) -> Path:
    home = tmp / "tibco"
    (home / "bw" / "6.12").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    return home


class UninstallCleanupTest(unittest.TestCase):
    def setUp(self):
        self.d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = Path(self.tmp.name)
        self.out = tmp / "out"
        src = self.out / "dist" / "palette" / self.d.palette.version
        (src / "lib").mkdir(parents=True)
        (src / "lib" / "bwextension.ini").write_text("x")
        (src / "p2repos").mkdir()
        self.home = fake_bw_home(tmp)
        self.parent = self.home / "bw" / "palettes" / self.d.palette.name.lower()

    def test_purge_removes_the_empty_palette_folder(self):
        install(self.d, self.home, self.out, studio=False)
        uninstall(self.d, self.home, self.out, studio=False, purge=True)
        self.assertFalse(self.parent.exists())
        self.assertTrue((self.home / "bw" / "palettes").is_dir())

    def test_purge_keeps_other_installed_versions(self):
        install(self.d, self.home, self.out, studio=False)
        other = self.parent / "0.9.0"
        other.mkdir()
        uninstall(self.d, self.home, self.out, studio=False, purge=True)
        self.assertTrue(other.is_dir())
        self.assertFalse((self.parent / self.d.palette.version).exists())

    def test_without_purge_the_files_stay(self):
        install(self.d, self.home, self.out, studio=False)
        uninstall(self.d, self.home, self.out, studio=False)
        self.assertTrue((self.parent / self.d.palette.version).is_dir())


if __name__ == "__main__":
    unittest.main()
