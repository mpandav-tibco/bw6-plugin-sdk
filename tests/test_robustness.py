import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from palettekit.build import _preflight_build
from palettekit.descriptor import load
from palettekit.verify import verify_workspace

ROOT = Path(__file__).resolve().parent.parent
BIN = [sys.executable, "-m", "palettekit.cli"]


class RobustnessTest(unittest.TestCase):
    def test_preflight_build_reports_missing_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "bw" / "6.12").mkdir(parents=True)
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            with self.assertRaises(SystemExit) as ctx:
                _preflight_build(home)
            msg = str(ctx.exception)
            self.assertIn("missing", msg)

    def test_cli_generate_invalid_descriptor(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.yaml"
            p.write_text("palette: {name: Bad-Name, package: com.acme.x}\nactivities: [{name: A}]\n")
            r = subprocess.run(BIN + ["generate", "-d", str(p), "-o", str(Path(tmp) / "out")],
                               cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("valid identifier", r.stdout + r.stderr)

    def test_verify_catches_missing_bundle_symbolic_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            proj = ws / "com.acme.palette.demo.runtime"
            (proj / "META-INF").mkdir(parents=True)
            (proj / "OSGI-INF").mkdir(parents=True)
            (proj / "META-INF" / "MANIFEST.MF").write_text("Bundle-Version: 1.0.0\n")
            (proj / "OSGI-INF" / "c.xml").write_text("<scr:component xmlns:scr='http://www.osgi.org/xmlns/scr/v1.1.0' name='x' factory='com.tibco.bw.palette.demo.X'><implementation class='com.acme.X'/></scr:component>")
            # create class so SCR class check passes? no, class is missing but also manifest missing symbolic name
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn("Bundle-SymbolicName", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
