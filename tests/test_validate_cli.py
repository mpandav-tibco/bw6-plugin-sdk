import json
import subprocess
import sys
import unittest
from pathlib import Path


class ValidateCliTest(unittest.TestCase):
    def test_validate_json(self):
        root = Path(__file__).resolve().parents[1]
        r = subprocess.run([sys.executable, "-m", "palettekit.cli", "validate", "-d", "examples/graphql-connector/palette.yaml", "--json"], cwd=root, capture_output=True, text=True, check=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["palette"], "GraphQL")


if __name__ == "__main__":
    unittest.main()
