import tempfile
import unittest
from pathlib import Path

from palettekit.build import finalize_versions
from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.verify import verify_workspace

ROOT = Path(__file__).resolve().parent.parent


class VerifyExtraTest(unittest.TestCase):
    def test_verify_catches_missing_plugin_xml(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            render(d, ws)
            finalize_versions(ws, "202601010000")
            # break a design project
            plugin = ws / "com.acme.bw.demotools.palette.demotools.design" / "plugin.xml"
            plugin.unlink()
            with self.assertRaises(SystemExit) as ctx:
                verify_workspace(ws)
            self.assertIn("missing plugin.xml", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
