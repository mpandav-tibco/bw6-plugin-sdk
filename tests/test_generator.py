import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "demo-tools" / "palette.yaml"


class GeneratorTest(unittest.TestCase):
    def test_render_example(self):
        d = load(EXAMPLE)
        with tempfile.TemporaryDirectory() as tmp:
            out = render(d, Path(tmp) / "workspace")
            design = out / "com.acme.bw.demotools.palette.demotools.design"
            model = out / "com.acme.bw.demotools.palette.demotools.model"
            runtime = out / "com.acme.bw.demotools.palette.demotools.runtime"

            self.assertTrue((design / "plugin.xml").is_file())
            self.assertTrue((design / "schema" / "PriceOrderSchema.xsd").is_file())
            self.assertTrue((model / "model" / "demotools.activity.ecore").is_file())
            self.assertTrue((runtime / "OSGI-INF" / "priceorder.xml").is_file())

            for path in out.rglob("*"):
                if path.is_file() and path.suffix in {".xml", ".java", ".properties", ".MF", ".xsd"}:
                    self.assertNotIn("@@", path.read_text(errors="ignore"), str(path))

            plugin_xml = (design / "plugin.xml").read_text()
            self.assertIn('activityTypeID="bw.demotools.priceorder"', plugin_xml)

            component = (runtime / "OSGI-INF" / "priceorder.xml").read_text()
            self.assertIn('factory="com.tibco.bw.palette.demotools.PriceOrder"', component)

    def test_graphql_support_class_is_generated(self):
        d = load(ROOT / "examples" / "graphql-query" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out = render(d, Path(tmp) / "workspace")
            runtime = out / "com.acme.bw.graphql.palette.graphql.runtime"
            support = (runtime / "src" / "com" / "acme" / "bw" / "graphql" / "palette"
                       / "graphql" / "runtime" / "GraphQLSupport.java")
            self.assertTrue(support.is_file(), support)
            self.assertIn("class GraphQLSupport", support.read_text())


if __name__ == "__main__":
    unittest.main()
