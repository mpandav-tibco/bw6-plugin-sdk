import tempfile
import unittest
from pathlib import Path

from palettekit.verify import verify_palette, verify_workspace


def make_workspace(root: Path) -> Path:
    ws = root / "workspace"
    design = ws / "com.acme.design"
    (design / "META-INF").mkdir(parents=True)
    (design / "src" / "com" / "acme").mkdir(parents=True)
    (design / "src" / "com" / "acme" / "Echo.java").write_text("package com.acme; class Echo {}")
    (design / "plugin.xml").write_text("""
<plugin>
  <extension point="com.tibco.bw.design.ActivityTypeConfigEMF">
    <config activityTypeID="bw.acme.echo" eClassName="Echo" ePackageNSURI="http://ns.acme.com/acme"/>
  </extension>
</plugin>
""")
    (design / "OSGI-INF").mkdir()
    (design / "OSGI-INF" / "echo.xml").write_text("""
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0" factory="com.tibco.bw.palette.acme.Echo" name="bw.acme.echo">
  <implementation class="com.acme.Echo"/>
</scr:component>
""")
    (design / "schema").mkdir()
    (design / "schema" / "Echo.xsd").write_text(
        '<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema"><xsd:element name="EchoInput"/></xsd:schema>'
    )
    model = ws / "com.acme.model"
    (model / "model").mkdir(parents=True)
    (model / "model" / "acme.ecore").write_text(
        '<ecore:EPackage xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="acme" nsURI="http://ns.acme.com/acme">'
        '<eClassifiers xsi:type="ecore:EClass" name="Echo" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"/>'
        "</ecore:EPackage>"
    )
    return ws


class VerifyTest(unittest.TestCase):
    def test_valid_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = make_workspace(Path(tmp))
            verify_workspace(ws)

    def test_duplicate_xsd_element_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = make_workspace(Path(tmp))
            (ws / "com.acme.design" / "schema" / "Bad.xsd").write_text(
                '<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema">'
                '<xsd:element name="A"/><xsd:element name="A"/></xsd:schema>'
            )
            with self.assertRaises(SystemExit):
                verify_workspace(ws)

    def test_bad_scr_factory_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = make_workspace(Path(tmp))
            component = ws / "com.acme.design" / "OSGI-INF" / "echo.xml"
            component.write_text(component.read_text().replace(
                'factory="com.tibco.bw.palette.acme.Echo"', 'factory="com.acme.Echo"'))
            with self.assertRaises(SystemExit):
                verify_workspace(ws)

    def test_scr_class_in_src_custom_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = make_workspace(Path(tmp))
            design = ws / "com.acme.design"
            custom = design / "src-custom" / "com" / "acme"
            custom.mkdir(parents=True)
            (design / "src" / "com" / "acme" / "Echo.java").rename(custom / "Echo.java")
            verify_workspace(ws)

    def test_palette_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            palette = Path(tmp) / "palette"
            (palette / "lib").mkdir(parents=True)
            (palette / "lib" / "bwextension.ini").write_text("product.name=x\n")
            (palette / "runtime" / "plugins").mkdir(parents=True)
            (palette / "runtime" / "plugins" / "com.acme.model_1.0.0.jar").write_text("")
            (palette / "runtime" / "plugins" / "com.acme.runtime_1.0.0.jar").write_text("")
            (palette / "p2repos" / "features").mkdir(parents=True)
            (palette / "p2repos" / "features" / "com.acme.feature_1.0.0.jar").write_text("")
            verify_palette(palette)


if __name__ == "__main__":
    unittest.main()
