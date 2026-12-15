"""Guard: the SDK must stay connector-neutral.

Connector behaviour (GraphQL, REST, Kafka, ...) belongs in a connector's own
``logic/`` folder, as in ``examples/graphql-connector``.  The SDK sources under
``palettekit/`` may not name a specific connector or protocol.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SDK = ROOT / "palettekit"

# Connector / protocol names that must not appear in SDK sources.
# Vendored third-party files (ui/static/vendor, *.min.js) are not ours to police.
FORBIDDEN = re.compile(r"graphql|gql", re.IGNORECASE)
SUFFIXES = {".py", ".java", ".xml", ".json", ".yaml", ".yml", ".js", ".html", ".css", ".txt", ".md"}


class SdkIsGenericTest(unittest.TestCase):
    def test_sdk_sources_name_no_connector(self):
        hits = []
        for path in sorted(SDK.rglob("*")):
            if (not path.is_file() or path.suffix not in SUFFIXES or "__pycache__" in path.parts
                    or "vendor" in path.parts or path.name.endswith(".min.js")):
                continue
            for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if FORBIDDEN.search(line):
                    hits.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:100]}")
        self.assertEqual(hits, [], "connector-specific text in the SDK:\n" + "\n".join(hits))

    def test_no_connector_runtime_variants_registered(self):
        from palettekit import runtime_templates
        self.assertEqual(sorted(runtime_templates._BUILDERS), ["async", "signalin", "starter"])


if __name__ == "__main__":
    unittest.main()
