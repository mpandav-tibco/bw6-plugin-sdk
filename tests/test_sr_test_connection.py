"""Shared-resource ``testConnection`` hook (design-time "Test Connection").

A shared resource may declare ``testConnection: true`` (or
``{label: ...}``). Generation then adds a button section to the SR editor:
a button plus a read-only result label under the resource's fields. Clicking
the button calls a user-owned ``logic/design/<Resource>ConnectionTester``
class off the UI thread; the generated section shows the ``TestResult``
outcome and never throws into the UI.
"""

import tempfile
import unittest
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors, unknown_keys
from palettekit.plan import format_plan
from palettekit.sharedresource_generator import generate_shared_resources
from tests.bwenv import bw_home

ROOT = Path(__file__).resolve().parent.parent
DESIGN_PROJECT = "com.example.diagtools.sharedresource.apiconnection.design"
SECTION_PKG = (
    "com.example.diagtools.sharedresource.apiconnection.design.sections"
)


def descriptor_text(test_connection: str = "    testConnection: true\n",
                    fields: str | None = None) -> str:
    if fields is None:
        fields = (
            '      - { name: baseUrl, type: string, label: Base URL, '
            'default: "http://localhost:8080" }\n'
            "      - { name: timeout, type: int, label: Timeout, default: 30000 }\n"
        )
    return (
        "palette:\n"
        "  name: DiagTools\n"
        "  displayName: Diag Tools\n"
        "  package: com.example.diagtools\n"
        "  namespace: http://ns.example.com/bw/palette/diagtools\n"
        "  version: 1.0.0\n"
        "  provider: Example\n"
        "\n"
        "activities:\n"
        "  - name: Probe\n"
        "    description: Probes a target.\n"
        "    kind: sync\n"
        "    resource: ApiConnection\n"
        "    input:\n"
        "      - { name: ping, type: string }\n"
        "    output:\n"
        "      - { name: pong, type: string }\n"
        "\n"
        "sharedResources:\n"
        "  - name: ApiConnection\n"
        "    displayName: API Connection\n"
        f"{test_connection}"
        "    fields:\n"
        f"{fields}"
    )


def _write(tmp: Path, text: str) -> Path:
    path = tmp / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _load(tmp: Path, text: str):
    return load(_write(tmp, text))


def _render(tmp: Path, ws_name: str = "ws", text: str | None = None):
    descriptor = _load(tmp, text if text is not None else descriptor_text())
    workspace = tmp / ws_name
    generate_shared_resources(descriptor, workspace)
    return descriptor, workspace


def _design_file(workspace: Path, name: str) -> Path:
    hits = sorted(p for p in workspace.rglob(name)
                  if DESIGN_PROJECT in p.relative_to(workspace).parts)
    assert hits, f"no built {name} in the SR design bundle under {workspace}"
    return hits[0]


class SrTestConnectionDescriptorTest(unittest.TestCase):
    def test_absent_and_false_mean_no_test_connection(self):
        for text in (descriptor_text(""), descriptor_text("    testConnection: false\n")):
            with self.subTest(text=text.splitlines()[20]), \
                    tempfile.TemporaryDirectory() as td:
                resource = _load(Path(td), text).shared_resources[0]
                self.assertIsNone(resource.test_connection)

    def test_true_and_empty_mapping_default_the_label(self):
        for line in ("    testConnection: true\n", "    testConnection: {}\n"):
            with self.subTest(line=line.strip()), tempfile.TemporaryDirectory() as td:
                resource = _load(Path(td), descriptor_text(line)).shared_resources[0]
                self.assertIsNotNone(resource.test_connection)
                self.assertEqual(resource.test_connection.label, "Test Connection")

    def test_custom_label_is_kept(self):
        with tempfile.TemporaryDirectory() as td:
            text = descriptor_text('    testConnection: { label: "Ping the API" }\n')
            resource = _load(Path(td), text).shared_resources[0]
            self.assertEqual(resource.test_connection.label, "Ping the API")

    def test_test_connection_requires_at_least_one_field(self):
        for fields in (None,):
            with tempfile.TemporaryDirectory() as td:
                text = descriptor_text(fields=fields)
                # strip the field lines, leaving an empty fields list
                text = text.replace(
                    '      - { name: baseUrl, type: string, label: Base URL, '
                    'default: "http://localhost:8080" }\n'
                    "      - { name: timeout, type: int, label: Timeout, default: 30000 }\n",
                    "")
                with self.assertRaisesRegex(ValueError, "testConnection.*field"):
                    _load(Path(td), text)

    def test_invalid_test_connection_shapes_are_rejected(self):
        bad = [
            '    testConnection: "yes"\n',
            "    testConnection: 1\n",
            "    testConnection: [Test Connection]\n",
            '    testConnection: { label: "" }\n',
            '    testConnection: { label: "   " }\n',
            "    testConnection: { label: 3 }\n",
            "    testConnection: { label: true }\n",
            '    testConnection: { label: Ping, tooltip: Tip }\n',
            "    testConnection: { bogus: true }\n",
        ]
        for line in bad:
            with self.subTest(line=line.strip()), tempfile.TemporaryDirectory() as td, \
                    self.assertRaisesRegex(ValueError, "testConnection"):
                _load(Path(td), descriptor_text(line))

    def test_custom_section_named_test_connection_clashes(self):
        text = descriptor_text().replace(
            "    displayName: API Connection\n",
            "    displayName: API Connection\n"
            "    customSections:\n"
            "      - { name: TestConnection }\n")
        with tempfile.TemporaryDirectory() as td, \
                self.assertRaisesRegex(ValueError, "clash"):
            _load(Path(td), text)

    def test_field_section_named_test_connection_clashes(self):
        fields = (
            "      - { name: baseUrl, type: string, section: TestConnection }\n"
        )
        with tempfile.TemporaryDirectory() as td, \
                self.assertRaisesRegex(ValueError, "clash"):
            _load(Path(td), descriptor_text(fields=fields))

    def test_schema_covers_test_connection(self):
        schema = descriptor_schema()
        resource = schema["$defs"]["sharedResource"]["properties"]
        self.assertIn("testConnection", resource)
        definition = schema["$defs"]["testConnection"]
        self.assertEqual(definition["additionalProperties"], False)
        self.assertEqual(sorted(definition["properties"]), ["label"])
        for value in (True, {"label": "Ping the API"}, {}):
            data = {"palette": {"name": "X", "package": "com.example.x"},
                    "activities": [{"name": "A"}],
                    "sharedResources": [{"name": "R", "testConnection": value,
                                         "fields": [{"name": "f"}]}]}
            self.assertEqual(semantic_errors(data), [])
            self.assertEqual(unknown_keys(data), [])

    def test_plan_lists_the_test_connection_tester(self):
        with tempfile.TemporaryDirectory() as td:
            descriptor = _load(Path(td), descriptor_text())
            self.assertIn("test connection", format_plan(descriptor))
            self.assertIn("ApiConnectionConnectionTester", format_plan(descriptor))


class SrTestConnectionGenerationTest(unittest.TestCase):
    def test_section_has_button_async_run_and_result_label(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            section = _design_file(
                workspace, "ApiConnectionTestConnectionSection.java").read_text(
                    encoding="utf-8")
            self.assertIn("extends AbstractBWSharedResourceSection", section)
            self.assertIn('return "Test Connection";', section)
            self.assertIn(
                "private org.eclipse.swt.widgets.Button testConnectionButton;", section)
            self.assertIn(
                "private org.eclipse.swt.widgets.Label testConnectionResult;", section)
            # the result label is a plain SWT label (a BWFieldFactory caption
            # label would append ":") adapted to the form's colours
            self.assertIn(
                "new org.eclipse.swt.widgets.Label(row, org.eclipse.swt.SWT.NONE)", section)
            self.assertIn("toolkit.adapt(testConnectionResult, false, false);", section)
            self.assertNotIn('createLabel(row, "", ', section)
            self.assertIn(
                'BWFieldFactory.getInstance().createButton(', section)
            self.assertIn('"Test Connection"', section)
            self.assertIn("addSelectionListener", section)
            self.assertIn("onTestConnectionClicked()", section)
            # runs off the UI thread and reports back with asyncExec
            self.assertIn("new Thread(", section)
            self.assertIn("display.asyncExec(", section)
            self.assertIn("testConnectionButton.setEnabled(false)", section)
            self.assertIn("testConnectionButton.setEnabled(true)", section)
            self.assertIn("catch (Throwable", section)
            self.assertIn('"OK', section)
            self.assertIn('"Failed', section)
            # the EMF model object is passed typed, never read through eGet
            self.assertIn("instanceof ApiConnection", section)
            self.assertIn("(ApiConnection) getInput()", section)
            self.assertIn("new ApiConnectionConnectionTester().test(config)", section)
            self.assertNotIn("eGet(", section)
            self.assertNotIn("getEStructuralFeature(", section)

    def test_page_registers_section_after_generated_sections(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            page = _design_file(workspace, "ApiConnectionPage.java").read_text(
                encoding="utf-8")
            self.assertIn(
                "addSectionControl(body, new ApiConnectionTestConnectionSection());",
                page)
            main = page.index("new ApiConnectionMainSection()")
            test_section = page.index("new ApiConnectionTestConnectionSection()")
            self.assertLess(main, test_section)

    def test_test_result_is_generated_in_the_design_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            result = _design_file(workspace, "TestResult.java").read_text(
                encoding="utf-8")
            self.assertIn(f"package {SECTION_PKG};", result)
            self.assertIn("public final boolean ok;", result)
            self.assertIn("public final String message;", result)
            self.assertIn("public TestResult(boolean ok, String message)", result)
            self.assertIn("public boolean isOk()", result)
            self.assertIn("public String getMessage()", result)

    def test_tester_stub_created_once_with_contract_and_compiles_shape(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            stub = tmp / "logic" / "design" / "ApiConnectionConnectionTester.java"
            self.assertTrue(stub.is_file(), stub)
            text = stub.read_text(encoding="utf-8")
            self.assertIn(f"package {SECTION_PKG};", text)
            self.assertIn("public class ApiConnectionConnectionTester", text)
            self.assertIn(
                "public TestResult test(ApiConnection config) throws Exception", text)
            self.assertIn("not implemented", text.lower())
            self.assertIn("return new TestResult(false,", text)
            # the typed getter example is present but commented out
            commented = [line for line in text.splitlines()
                         if line.lstrip().startswith("//")]
            self.assertTrue(any("config.getBaseUrl()" in line for line in commented), text)
            live = [line for line in text.splitlines()
                    if not line.lstrip().startswith("//")]
            self.assertFalse(any("config.getBaseUrl()" in line for line in live), text)
            # the design bundle must not depend on the runtime bundle
            self.assertIn("design bundle", text)
            self.assertNotIn(".runtime.", text)

    def test_tester_copied_into_design_bundle_not_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            built = _design_file(workspace, "ApiConnectionConnectionTester.java")
            self.assertIn(DESIGN_PROJECT, built.relative_to(workspace).parts)
            runtime_hits = [p for p in workspace.rglob("ApiConnectionConnectionTester.java")
                            if ".runtime" in p.as_posix()]
            self.assertEqual(runtime_hits, [])

    def test_tester_is_never_overwritten_and_package_and_import_normalised(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            stub = tmp / "logic" / "design" / "ApiConnectionConnectionTester.java"
            mine = stub.read_text(encoding="utf-8")
            mine = mine.replace(f"package {SECTION_PKG};", "package wrong.pkg;")
            mine = mine.replace(
                "com.example.diagtools.sharedresource.apiconnection.apiconnection.",
                "wrong.sharedresource.apiconnection.apiconnection.")
            mine += "\n// MINE\n"
            stub.write_text(mine, encoding="utf-8")

            _, workspace = _render(tmp, "ws2")
            self.assertEqual(stub.read_text(encoding="utf-8"), mine)
            built = _design_file(workspace, "ApiConnectionConnectionTester.java").read_text(
                encoding="utf-8")
            self.assertIn(f"package {SECTION_PKG};", built)
            self.assertIn(
                "import com.example.diagtools.sharedresource.apiconnection."
                "apiconnection.ApiConnection;", built)
            self.assertIn("// MINE", built)
            self.assertNotIn("wrong.pkg", built)
            self.assertNotIn("wrong.sharedresource", built)

    def test_custom_label_drives_button_and_header(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            text = descriptor_text('    testConnection: { label: "Ping the API" }\n')
            _, workspace = _render(tmp, text=text)
            section = _design_file(
                workspace, "ApiConnectionTestConnectionSection.java").read_text(
                    encoding="utf-8")
            self.assertIn('return "Ping the API";', section)
            self.assertIn('"Ping the API"', section)

    def test_without_test_connection_nothing_is_generated(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp, text=descriptor_text(""))
            self.assertEqual(
                list(workspace.rglob("ApiConnectionTestConnectionSection.java")), [])
            self.assertEqual(list(workspace.rglob("TestResult.java")), [])
            self.assertEqual(list(workspace.rglob("ApiConnectionConnectionTester.java")), [])
            page = _design_file(workspace, "ApiConnectionPage.java").read_text(
                encoding="utf-8")
            self.assertNotIn("TestConnectionSection", page)
            logic_design = tmp / "logic" / "design"
            self.assertEqual(
                list(logic_design.glob("*.java")) if logic_design.exists() else [], [])


class UiShowcaseTestConnectionTest(unittest.TestCase):
    def test_ui_showcase_declares_test_connection_with_a_real_tester(self):
        descriptor = load(ROOT / "examples" / "ui-showcase" / "palette.yaml")
        resource = next(r for r in descriptor.shared_resources
                        if r.name == "ShowcaseClient")
        self.assertIsNotNone(resource.test_connection)
        self.assertEqual(resource.test_connection.label, "Test Connection")
        tester = (ROOT / "examples" / "ui-showcase" / "logic" / "design"
                  / "ShowcaseClientConnectionTester.java")
        self.assertTrue(tester.is_file(), tester)
        text = tester.read_text(encoding="utf-8")
        self.assertIn(
            "package com.acme.bw.uishowcase.sharedresource.showcaseclient"
            ".design.sections;", text)
        self.assertIn(
            "public TestResult test(ShowcaseClient config) throws Exception", text)
        self.assertIn("config.getEndpoint()", text)
        self.assertIn("config.getPort()", text)
        self.assertIn("new TestResult(true,", text)
        self.assertNotIn("not implemented", text.lower())


class SrTestConnectionCompileTest(unittest.TestCase):
    @unittest.skipUnless(bw_home(), "BW6 installation not available")
    def test_generated_test_connection_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(descriptor_text(), encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, bw_home(), root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()
