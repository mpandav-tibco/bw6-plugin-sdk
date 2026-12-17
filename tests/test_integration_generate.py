import tempfile
import unittest
from pathlib import Path

from palettekit.build import finalize_versions
from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sdk_generator import generate as generate_sdk
from palettekit.sharedresource_generator import generate_shared_resources
from palettekit.verify import verify_workspace


class IntegrationGenerateTest(unittest.TestCase):
    def test_generate_and_verify_graphql_workspace(self):
        root = Path(__file__).resolve().parents[1]
        desc = load(root / "examples" / "graphql-connector" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            render(desc, out)
            generate_shared_resources(desc, out)
            finalize_versions(out, "202601010000")
            result = verify_workspace(out)
            self.assertIsNone(result)

    def test_generate_sdk_palette_descriptor(self):
        root = Path(__file__).resolve().parents[1]
        desc = load(root / "examples" / "sdk-palette" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            generate_sdk(desc, out, Path(td) / "staging")
            if desc.shared_resources:
                generate_shared_resources(desc, out)
            finalize_versions(out, "202601010000")
            result = verify_workspace(out)
            self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
