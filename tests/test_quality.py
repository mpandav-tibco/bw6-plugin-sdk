import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.doctor import run as doctor_run
from palettekit.plan import format_plan
from palettekit.scaffold import init as scaffold_init
from palettekit.verify import verify_palette, verify_workspace

ROOT = Path(__file__).resolve().parent.parent


class QualityTest(unittest.TestCase):
    def test_descriptor_rejects_invalid_identifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "palette.yaml"
            p.write_text("""palette:
  name: Bad-Name
  package: com.acme.x
activities:
  - name: A
    output: [{name: ok, type: string}]
""")
            with self.assertRaises(ValueError):
                load(p)

    def test_descriptor_rejects_duplicate_field_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "palette.yaml"
            p.write_text("""palette:
  name: X
  package: com.acme.x
activities:
  - name: A
    input:
      - {name: dup, type: string}
      - {name: dup, type: string}
""")
            with self.assertRaises(ValueError):
                load(p)

    def test_plan_shows_shared_resources(self):
        d = load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        plan = format_plan(d)
        self.assertIn("Shared resources:", plan)
        self.assertIn("ApiConnection", plan)
        self.assertIn("one design, one model and one runtime plugin", plan)
        self.assertIn("5 Eclipse projects", plan)

    def test_scaffold_creates_descriptor(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = scaffold_init(Path(tmp) / "mytool", "MyTool", "com.example.mytool")
            self.assertTrue(out.exists())
            d = load(out)
            self.assertEqual(d.palette.name, "MyTool")

    def test_doctor_reports_missing_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            passed, failed = doctor_run(Path(tmp) / "nope")
            self.assertTrue(failed)
            names = [c.name for c in passed + failed]
            self.assertIn("Bundled JRE java", names)
            self.assertIn("p2 director launcher", names)

    def test_verify_workspace_catches_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "bad.txt").write_text("hello @@OOPS@@")
            with self.assertRaises(SystemExit):
                verify_workspace(ws)

    def test_verify_palette_catches_missing_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp)
            (palette / "runtime" / "plugins").mkdir(parents=True)
            (palette / "p2repos" / "features").mkdir(parents=True)
            with self.assertRaises(SystemExit):
                verify_palette(palette)


if __name__ == "__main__":
    unittest.main()
