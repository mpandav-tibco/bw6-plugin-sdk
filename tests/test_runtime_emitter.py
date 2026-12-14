"""Regression tests: activity runtime Java is built by the typed emitter.

The runtime variants used to be ``@@PLACEHOLDER@@`` text templates.  These
tests pin the emitter path: every built-in variant must produce ``JavaFile``
objects, the rendered sources must be fully resolved, and the key structure of
each activity kind must survive.
"""
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.java_emitter import JavaFile
from palettekit.render_model import build_render_model
from palettekit.runtime_templates import build_runtime_sources
from palettekit.sdk_generator import generate as generate_sdk

ROOT = Path(__file__).resolve().parent.parent


class RuntimeEmitterTest(unittest.TestCase):
    def _runtime_sources(self, workspace: Path) -> list[Path]:
        return sorted(p for p in workspace.rglob("*.java")
                      if p.name.endswith(("SynchronousActivity.java",
                                          "AsynchronousActivity.java",
                                          "EventSource.java",
                                          "GraphQLSupport.java")))

    def test_builtin_variants_are_emitter_files(self):
        for example in ("demo-tools", "graphql-connector", "sdk-palette"):
            descriptor = load(ROOT / "examples" / example / "palette.yaml")
            for activity in descriptor.activities:
                with self.subTest(example=example, activity=activity.name):
                    rm = build_render_model(descriptor, activity=activity)
                    sources = build_runtime_sources(rm)
                    self.assertIsNotNone(sources)
                    self.assertTrue(sources)
                    for source in sources:
                        # GraphQL/async/starter are emitter ASTs; the typed sync
                        # logic files are rendered text (see logic_codegen).
                        if source.java_file is not None:
                            self.assertIsInstance(source.java_file, JavaFile)
                        else:
                            self.assertIsNotNone(source.text)
                        self.assertNotIn("@@", source.render())

    def test_runtime_sources_are_fully_resolved(self):
        for example in ("demo-tools", "graphql-connector", "sdk-palette"):
            descriptor = load(ROOT / "examples" / example / "palette.yaml")
            with tempfile.TemporaryDirectory() as td:
                workspace = Path(td) / "ws"
                if len(descriptor.activities) > 1:
                    generate_sdk(descriptor, workspace, Path(td) / "staging")
                else:
                    render(descriptor, workspace)
                sources = self._runtime_sources(workspace)
                self.assertTrue(sources, example)
                for path in sources:
                    text = path.read_text()
                    self.assertNotIn("@@", text, str(path))
                    if path.name != "GraphQLSupport.java":
                        self.assertIn("@Property", text, str(path))

    def test_generic_activity_structure(self):
        descriptor = load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td) / "ws"
            generate_sdk(descriptor, workspace, Path(td) / "staging")
            async_source = next(workspace.rglob("SendRequestAsynchronousActivity.java")).read_text()
            self.assertIn("class SendRequestAsynchronousActivity<N> extends AsyncActivity<N>"
                          " implements ACMECONNECTConstants", async_source)
            self.assertIn("public N postExecute(final Serializable jobId", async_source)
            starter = next(workspace.rglob("ReceiveEventEventSource.java")).read_text()
            self.assertIn("class ReceiveEventEventSource<N> extends EventSource<N>"
                          " implements ACMECONNECTConstants", starter)
            self.assertIn("public boolean isStarted()", starter)

    def test_graphql_activity_structure(self):
        descriptor = load(ROOT / "examples" / "graphql-connector" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            workspace = Path(td) / "ws"
            generate_sdk(descriptor, workspace, Path(td) / "staging")
            query = next(workspace.rglob("GraphQLQuerySynchronousActivity.java")).read_text()
            # the example's logic/ files are the connector; nothing connector-specific is generated
            self.assertIn("class GraphQLQuerySynchronousActivity<N>", query)
            self.assertIn("throw new GraphQLQueryFaultException(", query)
            base = next(workspace.rglob("GraphQLQueryActivityBase.java")).read_text()
            self.assertIn('b.startElement(ns, "GraphQLQueryOutput", "ns0");', base)
            self.assertFalse(list(workspace.rglob("GraphQLSupport.java")))
            subscription = next(workspace.rglob("GraphQLSubscriptionEventSource.java")).read_text()
            self.assertIn("class GraphQLSubscriptionEventSource<N> extends EventSource<N>", subscription)
            self.assertIn("GraphQLClientResource", subscription)

    def test_no_text_substituted_variant_templates_remain(self):
        self.assertFalse((ROOT / "palettekit" / "templates" / "variants").exists())


if __name__ == "__main__":
    unittest.main()
