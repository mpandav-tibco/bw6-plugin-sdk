import tempfile
import unittest
import zipfile
from pathlib import Path

from palettekit.engine import find_studio_sources, generate_config


def make_bundle(path: Path, symbolic: str, version: str = "1.0.0") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "META-INF/MANIFEST.MF",
            f"Manifest-Version: 1.0\nBundle-SymbolicName: {symbolic}\nBundle-Version: {version}\n",
        )


class EngineConfigTest(unittest.TestCase):
    def test_generate_config_from_a_fake_bw_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "tibco"
            bw = home / "bw" / "6.12"
            make_bundle(bw / "system" / "shared" / "com.acme.runtime_1.0.0.jar", "com.acme.runtime")
            (bw / "system" / "lib" / "common").mkdir(parents=True)
            (bw / "system" / "lib" / "common" / "org.eclipse.osgi_3.18.600.jar").write_text("")

            module = Path(tmp) / "MyModule"
            (module / "META-INF").mkdir(parents=True)
            (module / "bin").mkdir()
            (module / "META-INF" / "MANIFEST.MF").write_text(
                "Manifest-Version: 1.0\nBundle-SymbolicName: MyModule\nBundle-Version: 1.0.0\n"
            )

            config_dir = Path(tmp) / "config"
            generate_config(config_dir, home, "bw/6.12", [str(module)], session_projects=[module])

            ini = (config_dir / "config.ini").read_text()
            self.assertIn("osgi.bundles=", ini)
            self.assertIn("com.acme.runtime_1.0.0.jar", ini)
            self.assertIn("osgi.bundles.defaultStartLevel=5", ini)
            self.assertIn("osgi.configuration.cascaded=false", ini)

            dev = (config_dir / "dev.properties").read_text()
            self.assertIn("MyModule", dev)

    def test_studio_sources_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp).resolve()
            (ws / ".com.tibco.bw.rad").mkdir()
            (ws / ".com.tibco.bw.rad" / "BWApplication.launch").write_text("<launch/>")
            (ws / ".com.tibco.bw.rad" / "runtime.target").write_text("<target/>")
            cfg = ws / ".metadata" / ".plugins" / "org.eclipse.pde.core" / "BWApplication"
            cfg.mkdir(parents=True)
            (cfg / "config.ini").write_text("osgi.bundles=\n")

            found = find_studio_sources(ws)
            self.assertEqual(found["launch"], ws / ".com.tibco.bw.rad" / "BWApplication.launch")
            self.assertEqual(found["config"], cfg / "config.ini")
            self.assertEqual(found["runtime_target"], ws / ".com.tibco.bw.rad" / "runtime.target")


if __name__ == "__main__":
    unittest.main()
