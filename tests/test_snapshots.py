"""Snapshot tests for generated output; see tests/golden_support.py.

Each example is generated once in a temporary copy and compared with the
goldens under tests/golden: a manifest of every file, plus full text of the
high-signal ones. Accept an intentional change with

    UPDATE_GOLDEN=1 python3 -m unittest tests.test_snapshots
"""

import unittest

from tests import golden_support

EXAMPLES = (
    "async-activity",
    "custom-tab",
    "demo-tools",
    "dynamic-schema",
    "graphql-connector",
    "inheritance",
    "multi-sr-demo",
    "multi-tools",
    "schema-import",
    "sdk-palette",
    "signalin-activity",
    "starter-only",
    "ui-showcase",
)


class GeneratedOutputSnapshotTest(unittest.TestCase):
    def test_examples(self):
        for name in EXAMPLES:
            with self.subTest(example=name):
                golden_support.check_example(self, name)


class LogicStubSnapshotTest(unittest.TestCase):
    def test_demo_tools_stub(self):
        golden_support.check_stub(self, "demo-tools")


if __name__ == "__main__":
    unittest.main()
