import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palettekit.build import install
from palettekit.descriptor import load

ROOT = Path(__file__).resolve().parent.parent


def fake_bw_home(tmp: Path) -> Path:
    home = tmp / "tibco"
    (home / "bw" / "6.12").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    (home / "tools" / "p2director" / "eclipse" / "plugins").mkdir(parents=True)
    (home / "tools" / "p2director" / "eclipse" / "plugins" / "org.eclipse.equinox.launcher_1.0.0.jar").write_text("")
    # fake java
    java = home / "tibcojre64" / "17" / "Contents" / "Home" / "bin" / "java"
    java.parent.mkdir(parents=True)
    java.write_text("")
    return home


class InstallRollbackTest(unittest.TestCase):
    def test_install_rolls_back_on_p2_failure(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            out = tmp / "out"
            src = out / "dist" / "palette" / d.palette.version
            (src / "lib").mkdir(parents=True)
            (src / "lib" / "bwextension.ini").write_text("x")
            (src / "p2repos").mkdir()
            home = fake_bw_home(tmp)
            link = home / "bw" / "6.12" / "ext" / "palettes" / f"{d.palette.package}.{d.palette.name.lower()}.link"
            palette_dst = home / "bw" / "palettes" / d.palette.name.lower() / d.palette.version

            with mock.patch("palettekit.build._run_p2", side_effect=RuntimeError("boom")), \
                 mock.patch(
                     "palettekit.build._p2_ius",
                     return_value="com.acme.bw.demotools.palette.demotools.design"
                                  ".feature.feature.group"), \
                 self.assertRaises(RuntimeError):
                install(d, home, out, studio=True)

            self.assertFalse(link.exists())
            self.assertFalse(palette_dst.exists())
            self.assertFalse(link.with_suffix('.link.bak').exists())
            self.assertFalse(palette_dst.with_name(palette_dst.name + '.bak').exists())


if __name__ == "__main__":
    unittest.main()
