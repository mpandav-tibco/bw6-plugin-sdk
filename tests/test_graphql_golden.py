import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sharedresource_generator import generate_shared_resources


class GraphQLGoldenTest(unittest.TestCase):
    def test_graphql_descriptor_generates_sr_and_activity_refs(self):
        root = Path(__file__).resolve().parents[1]
        desc = load(root / "examples" / "graphql-connector" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "ws"
            # render first activity and ensure SR placeholders resolved
            render(desc, out)
            # generate shared resources
            generate_shared_resources(desc, out)

            # SR projects exist
            self.assertTrue((out / "com.tibco.bw.palette.graphql.sharedresource.graphqlclient.model").exists())
            self.assertTrue((out / "com.tibco.bw.palette.graphql.sharedresource.graphqlclient.design").exists())
            self.assertTrue((out / "com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime").exists())

            # runtime should reference GraphQLClientResource (generic placeholder resolved)
            runtime = next(out.glob("**/GraphQLQuerySynchronousActivity.java"))
            text = runtime.read_text()
            # the engine injects the resource the activity is bound to (official PDK pattern)
            self.assertIn("GraphQLClientResource", text)
            self.assertIn('@Property(name = "GraphqlClient")', text)
            self.assertNotIn("@@RESOURCE_", text)

            manifest = next(out.glob("com.tibco.bw.palette.graphql.palette.graphql.runtime/META-INF/MANIFEST.MF")).read_text()
            self.assertIn("com.tibco.bw.palette.graphql.sharedresource.graphqlclient.runtime", manifest)

            # SR design has an auth-type combo and auto-registered editor
            design = (out / "com.tibco.bw.palette.graphql.sharedresource.graphqlclient.design"
                      / "src/com/tibco/bw/palette/graphql/sharedresource/graphqlclient/design/sections")
            auth = (design / "GraphQLClientAuthenticationSection.java").read_text()
            self.assertIn("authTypeCombo", auth)
            self.assertIn("getGraphQLClient_AuthType", auth)
            # BASIC can take its credentials from a BW Identity Provider (identity viewer, sipResource)
            self.assertIn("createIdentityReferenceViewer", auth)
            self.assertIn("bindIndentityReference", auth)
            self.assertIn('"sipResource"', auth)
            impl = next(out.glob("**/GraphQLClientResourceImpl.java")).read_text()
            self.assertIn(".identityReferences", impl)
            self.assertTrue((design / "GraphQLClientConnectionSection.java").is_file())
            plugin = (out / "com.tibco.bw.palette.graphql.sharedresource.graphqlclient.design" / "plugin.xml").read_text()
            self.assertIn("GraphQLClientEditor", plugin)


if __name__ == "__main__":
    unittest.main()
