import tempfile
import unittest
from pathlib import Path

from palettekit.bwinstall import bw_dir, studio_profile_name


class BwInstallTest(unittest.TestCase):
    def test_bw_dir_autodetects_any_6x_version(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / "bw" / "6.13.1" / "system").mkdir(parents=True)
            (home / "bw" / "6.12.0" / "system").mkdir(parents=True)
            self.assertEqual(bw_dir(home).name, "6.13.1")

    def test_profile_name_detected_from_registry(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            reg = home / "eclipse-platform" / "bundlepool" / "1.0" / "org.eclipse.equinox.p2.engine" / "profileRegistry"
            (reg / "TIBCOBusinessStudio-5.1.profile").mkdir(parents=True)
            self.assertEqual(studio_profile_name(home), "TIBCOBusinessStudio-5.1")

    def test_profile_name_no_hardcoded_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / "studio").mkdir()
            with self.assertRaises(SystemExit):
                studio_profile_name(home)


if __name__ == "__main__":
    unittest.main()
