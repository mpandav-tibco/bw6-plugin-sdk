import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from palettekit.build import finalize_versions
from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sdk_generator import generate as generate_sdk
from palettekit.verify import verify_workspace

ROOT = Path(__file__).resolve().parent.parent
BIN = [sys.executable, "-m", "palettekit.cli"]


class GoldenRenderTest(unittest.TestCase):
    def test_demo_tools_render_and_verify(self):
        d = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            render(d, ws)
            finalize_versions(ws, "202601010000")
            verify_workspace(ws)
            self.assertTrue((ws / "com.acme.bw.demotools.palette.demotools.design" / "plugin.xml").is_file())
            self.assertTrue((ws / "com.acme.bw.demotools.palette.demotools.runtime" / "OSGI-INF" / "priceorder.xml").is_file())
            self.assertTrue((ws / "com.acme.bw.demotools.palette.demotools.design" / "schema" / "PriceOrderSchema.xsd").is_file())

    def test_multi_tools_render_and_verify(self):
        d = load(ROOT / "examples" / "multi-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            staging = Path(tmp) / "staging"
            generate_sdk(d, out, staging)
            finalize_versions(out, "202601010000")
            verify_workspace(out)
            # one design owns palette, other does not
            alpha = (out / "com.acme.bw.multitools.palette.multitools.design.alpha" / "plugin.xml").read_text()
            beta = (out / "com.acme.bw.multitools.palette.multitools.design.beta" / "plugin.xml").read_text()
            self.assertIn("com.tibco.bw.design.Palette", alpha)
            self.assertNotIn("com.tibco.bw.design.Palette", beta)

    def test_cli_plan_generate_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            # init
            r = subprocess.run(BIN + ["init", str(tmp / "proj"), "--name", "MyTool", "--package", "com.example.mytool"],
                               cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            desc = tmp / "proj" / "palette.yaml"
            self.assertTrue(desc.exists())

            # plan
            r = subprocess.run(BIN + ["plan", "-d", str(desc)], cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("MyTool 1.0.0", r.stdout)

            # generate
            out = tmp / "build"
            r = subprocess.run(BIN + ["generate", "-d", str(desc), "-o", str(out)], cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((out / "workspace").is_dir())

            # clean
            r = subprocess.run(BIN + ["clean", "-o", str(out)], cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertFalse(out.exists())

    def test_shared_resources_generate_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            r = subprocess.run(BIN + ["generate", "-d", str(ROOT / "examples/sdk-palette/palette.yaml"), "-o", str(out)],
                               cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            # shared resource projects created
            self.assertTrue((out / "workspace" / "com.acme.bw.connect.sharedresource.apiconnection.model").is_dir())
            self.assertTrue((out / "workspace" / "com.acme.bw.connect.sharedresource.apiconnection.design").is_dir())
            self.assertTrue((out / "workspace" / "com.acme.bw.connect.sharedresource.apiconnection.runtime").is_dir())


if __name__ == "__main__":
    unittest.main()
