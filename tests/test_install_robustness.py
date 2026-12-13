import tempfile
import unittest
from pathlib import Path

from palettekit.build import install
from palettekit.descriptor import load

ROOT = Path(__file__).resolve().parent.parent


def fake_bw_home(tmp: Path) -> Path:
    home = tmp / "tibco"
    (home / "bw" / "6.12").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    return home


class InstallRobustnessTest(unittest.TestCase):
    def test_install_missing_build_output(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            with self.assertRaises(SystemExit) as ctx:
                install(d, fake_bw_home(tmp), tmp / "out", studio=False)
            self.assertIn("build output not found", str(ctx.exception))

    def test_install_no_studio_copies_palette_and_writes_link(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            out = tmp / "out"
            src = out / "dist" / "palette" / d.palette.version
            (src / "lib").mkdir(parents=True)
            (src / "lib" / "bwextension.ini").write_text("x")
            (src / "p2repos").mkdir()
            home = fake_bw_home(tmp)
            install(d, home, out, studio=False)
            dst = home / "bw" / "palettes" / d.palette.name.lower() / d.palette.version
            self.assertTrue((dst / "lib" / "bwextension.ini").is_file())
            link = home / "bw" / "6.12" / "ext" / "palettes" / f"{d.palette.package}.{d.palette.name.lower()}.link"
            self.assertTrue(link.is_file())
            self.assertIn("layout=bw6ext", link.read_text())


if __name__ == "__main__":
    unittest.main()
