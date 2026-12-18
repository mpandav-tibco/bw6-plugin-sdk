"""Characterization tests for the branches of the UI/MCP/SDK/shared-resource
helpers that the existing suite did not reach.

These tests pin the current behaviour (return values, rendered Java snippets,
stderr text and file effects) so the complexity refactor of those helpers is
provably behaviour-neutral.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from palettekit import sdk_generator
from palettekit.descriptor import (
    Activity,
    Descriptor,
    Field,
    Palette,
    SharedResource,
    VisibilityRule,
)
from palettekit.java_emitter import Ref, render_statements
from palettekit.mcp_server import McpServer
from palettekit.sharedresource import sections as sr_sections
from palettekit.sharedresource.common import _fix_binding_field_layout
from palettekit.sharedresource.design import _write_wizard
from palettekit.ui import server


class PreviewStructureCharacterizationTest(unittest.TestCase):
    def test_full_preview_shape(self):
        model = {
            "palette": {"displayName": "DP", "name": "Ignored"},
            "sharedResources": [{
                "name": "SR", "displayName": "",
                "fields": [
                    {"name": "url", "label": "URL", "type": "string", "section": "Conn",
                     "default": "http://x", "enum": ["a", 1], "moduleProperty": False,
                     "optional": True, "visibleWhen": {"field": "mode", "equals": "a"},
                     "placeholder": "ph", "group": "g1"},
                    {"name": "timeout", "type": "int", "default": None},
                    {"name": "secret", "hidden": True},
                ],
            }],
            "activities": [{
                "name": "Act", "kind": "async",
                "input": [{"name": "q", "type": "long", "optional": True, "enum": [1],
                           "moduleProperty": False}],
                "fault": [{"name": "f"}],
                "properties": [{"name": "mode", "label": "Mode", "type": "string",
                                "tab": "advanced", "control": "combo", "enum": ["x"],
                                "valuesFrom": {"property": "src"},
                                "validation": {"regex": "a"}, "moduleProperty": False}],
            }],
        }
        url_field = {
            "name": "url", "label": "URL", "type": "string", "control": "combo",
            "default": "http://x", "enum": ["a", "1"], "moduleProperty": False,
            "optional": True, "visibleWhen": {"field": "mode", "equals": "a"},
            "enabledWhen": None, "requiredWhen": None, "readOnly": False,
            "placeholder": "ph", "group": "g1",
        }
        timeout_field = {
            "name": "timeout", "label": "timeout", "type": "int", "control": "spinner",
            "default": "", "enum": [], "moduleProperty": True, "optional": False,
            "visibleWhen": None, "enabledWhen": None, "requiredWhen": None,
            "readOnly": False, "placeholder": None, "group": None,
        }
        expected = {
            "palette": "DP",
            "sharedResources": [{
                "name": "SR", "displayName": "SR",
                "sections": [
                    {"name": "Conn", "fields": [url_field]},
                    {"name": "General", "fields": [timeout_field]},
                ],
            }],
            "activities": [{
                "name": "Act", "kind": "async",
                "input": [{"name": "q", "type": "long", "optional": True, "enum": ["1"],
                           "moduleProperty": False}],
                "output": [],
                "fault": [{"name": "f", "type": "string", "optional": False, "enum": [],
                           "moduleProperty": True}],
                "properties": [{"name": "mode", "label": "Mode", "type": "string",
                                "tab": "advanced", "control": "combo", "enum": ["x"],
                                "valuesFrom": {"property": "src"},
                                "validation": {"regex": "a"}, "moduleProperty": False,
                                "columns": None, "activityFilter": None}],
            }],
        }
        self.assertEqual(server.preview_structure(model), expected)


class _Token:
    def __init__(self, value):
        self.value = value
        self.start_mark = SimpleNamespace(column=0)


class _CA:
    def __init__(self):
        self.comment = None
        self.items = {}


class _CommentedMap(dict):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ca = _CA()


class _CommentedSeq(list):
    def __init__(self, *args):
        super().__init__(*args)
        self.ca = _CA()


class CaptureSeqCommentsBranchesTest(unittest.TestCase):
    def test_plain_sequence_without_ca_returns_empty(self):
        self.assertEqual(server._capture_seq_comments(["a", "b"]), ({}, None, {}))

    def test_dict_items_split_inline_and_rest_leading_and_trailing(self):
        first = _CommentedMap({"name": "a", "v": 1})
        first.ca.items["v"] = [None, None, _Token("# in1\n# before2\n"), None]
        second = _CommentedMap({"name": "b", "v": 2})
        second.ca.items["v"] = [None, None, _Token("# in2\n# after\n"), None]
        seq = _CommentedSeq([first, second])
        seq.ca.items = {0: ["x"]}
        leading, trailing, entries = server._capture_seq_comments(seq)
        self.assertEqual(leading[1][0], "\n# before2\n")
        self.assertIsNotNone(trailing)
        self.assertEqual(trailing[0], "\n# after\n")
        self.assertEqual(entries, {0: ["x"]})
        self.assertEqual(first.ca.items["v"][2].value, "# in1\n")
        self.assertEqual(second.ca.items["v"][2].value, "# in2\n")

    def test_dict_item_inline_only_and_missing_entry(self):
        with_comment = _CommentedMap({"name": "c"})
        with_comment.ca.items["name"] = [None, None, _Token("# only\n"), None]
        seq = _CommentedSeq([_CommentedMap({"name": "d"}), with_comment])
        leading, trailing, _entries = server._capture_seq_comments(seq)
        self.assertEqual(leading, {})
        self.assertIsNone(trailing)
        self.assertEqual(with_comment.ca.items["name"][2].value, "# only\n")

    def test_scalar_rest_on_last_item_becomes_trailing(self):
        seq = _CommentedSeq(["one", "two"])
        seq.ca.items[1] = [_Token("# t2\n# tail\n"), None, None, None]
        leading, trailing, _entries = server._capture_seq_comments(seq)
        self.assertEqual(leading, {})
        self.assertIsNotNone(trailing)
        self.assertEqual(trailing[0], "\n# tail\n")
        self.assertEqual(seq.ca.items[1][0].value, "# t2\n")

    def test_empty_dict_item_uses_scalar_entry(self):
        seq = _CommentedSeq([{}])
        seq.ca.items[0] = [_Token("# e\n# r\n"), None, None, None]
        leading, trailing, _entries = server._capture_seq_comments(seq)
        self.assertEqual(leading, {})
        self.assertIsNotNone(trailing)
        self.assertEqual(trailing[0], "\n# r\n")


class McpHandleBranchesTest(unittest.TestCase):
    def test_missing_or_non_string_method_is_invalid_request(self):
        srv = McpServer()
        for message in ({"jsonrpc": "2.0", "id": 1},
                        {"jsonrpc": "2.0", "id": 1, "method": 42},
                        {"jsonrpc": "2.0", "id": 1, "method": ""}):
            result = srv.handle(message)
            self.assertEqual(result, {
                "jsonrpc": "2.0", "id": 1,
                "error": {"code": -32600,
                          "message": "Invalid Request: method must be a string"},
            }, message)

    def test_unknown_notification_after_initialize_returns_none(self):
        srv = McpServer()
        srv.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertIsNone(srv.handle({"jsonrpc": "2.0", "method": "notifications/xyz"}))
        self.assertIsNone(srv.handle({"jsonrpc": "2.0", "method": "no/such/method"}))

    def test_generic_error_notification_warns_and_request_is_internal_error(self):
        srv = McpServer()
        err = io.StringIO()
        with mock.patch.object(srv, "_is_initialized", side_effect=RuntimeError("boom")), \
                redirect_stderr(err):
            notification = srv.handle({"jsonrpc": "2.0", "method": "notifications/xyz"})
            request = srv.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/list"})
        self.assertIsNone(notification)
        self.assertIn("[palettekit] warning: could not handle notification "
                      "notifications/xyz: RuntimeError: boom", err.getvalue())
        self.assertEqual(request, {
            "jsonrpc": "2.0", "id": 9,
            "error": {"code": -32603, "message": "Internal error: RuntimeError: boom"},
        })


class SdkPostprocessBranchesTest(unittest.TestCase):
    def test_unreadable_file_skipped_and_projects_rewritten(self):
        descriptor = Descriptor(
            palette=Palette(name="MyTools", display_name="My Tools",
                            package="com.example.bw.mytools",
                            namespace="http://ns.example.com/bw/palette/mytools",
                            version="1.0.0", provider="P"),
            activities=[Activity(name="Query"), Activity(name="Other")],
        )
        base = "com.example.bw.mytools.palette.mytools"
        with tempfile.TemporaryDirectory() as td:
            staging = Path(td) / "staging"
            design = staging / f"{base}.design"
            design.mkdir(parents=True)
            (design / "plugin.xml").write_text(
                '<extension point="com.tibco.bw.design.Palette">x</extension>\n'
                'ePackageNSURI="http://ns.example.com/bw/palette/mytools"\n'
                f'id="{base}.design"\n')
            (design / "icon.png").write_bytes(f"{base}.design".encode())
            model = staging / f"{base}.model"
            model.mkdir()
            (model / "a.txt").write_text(
                f'ns http://ns.example.com/bw/palette/mytools id {base}.model\n')
            (staging / "unreadable.txt").write_text("hello\n")

            original_read = Path.read_text

            def flaky_read(self, *args, **kwargs):
                if self.name == "unreadable.txt":
                    raise OSError("cannot read")
                return original_read(self, *args, **kwargs)

            with mock.patch.object(Path, "read_text", flaky_read):
                sdk_generator._postprocess(staging, descriptor, descriptor.activities[0],
                                           first=False)

            self.assertTrue((staging / f"{base}.design").is_dir())
            self.assertTrue((staging / f"{base}.model.query").is_dir())
            plugin = (staging / f"{base}.design" / "plugin.xml").read_text()
            self.assertNotIn("com.tibco.bw.design.Palette", plugin)
            self.assertIn(
                'ePackageNSURI="http://ns.example.com/bw/palette/mytools/Query"', plugin)
            self.assertIn(f'id="{base}.design"', plugin)
            self.assertNotIn(f'id="{base}.design.query"', plugin)
            model_text = (staging / f"{base}.model.query" / "a.txt").read_text()
            self.assertIn("http://ns.example.com/bw/palette/mytools/Query", model_text)
            self.assertIn(f"id {base}.model.query", model_text)
            self.assertEqual((staging / "unreadable.txt").read_text(), "hello\n")
            self.assertEqual((staging / f"{base}.design" / "icon.png").read_bytes(),
                             f"{base}.design".encode())


_LAYOUT_LINE = ("        {name}.setLayoutData(new org.eclipse.swt.layout.GridData("
                "org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));")


class FixBindingFieldLayoutBranchesTest(unittest.TestCase):
    def test_label_and_layout_and_refresh_inserted(self):
        code = "\n".join([
            "void initBindings() {",
            "    fooBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, combo, STRING);",
            "    barBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, text, STRING, barLabel);",
            "    bazBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, make(1, 2), STRING);",
            "}",
        ]) + "\n"
        expected = "\n".join([
            "void initBindings() {",
            "    fooBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, combo, STRING, fooLabel);",
            _LAYOUT_LINE.format(name="fooBindingField"),
            "    barBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, text, STRING, barLabel);",
            _LAYOUT_LINE.format(name="barBindingField"),
            "    bazBindingField = BWFieldFactory.getInstance()"
            ".createSRAttributeBindingField(cell, make(1, 2), STRING, bazLabel);",
            _LAYOUT_LINE.format(name="bazBindingField"),
            "        if (fooBindingField != null) { fooBindingField.refreshAvailableItems(); }",
            "        if (barBindingField != null) { barBindingField.refreshAvailableItems(); }",
            "        if (bazBindingField != null) { bazBindingField.refreshAvailableItems(); }",
            "}",
        ]) + "\n"
        self.assertEqual(_fix_binding_field_layout(code), expected)

    def test_existing_layout_data_not_duplicated(self):
        code = ("fooBindingField = BWFieldFactory.getInstance()"
                ".createSRAttributeBindingField(cell, combo, STRING, fooLabel);\n"
                "    fooBindingField.setLayoutData(existing);\n")
        self.assertEqual(_fix_binding_field_layout(code), code)

    def test_no_init_bindings_and_no_trailing_newline_preserved(self):
        code = ("xBindingField = BWFieldFactory.getInstance()"
                ".createSRAttributeBindingField(a, b, c);")
        expected = ("xBindingField = BWFieldFactory.getInstance()"
                    ".createSRAttributeBindingField(a, b, c, xLabel);\n"
                    + _LAYOUT_LINE.format(name="xBindingField"))
        self.assertEqual(_fix_binding_field_layout(code), expected)

    def test_unbalanced_init_bindings_gets_no_refresh(self):
        code = ("void initBindings() {\n"
                "    fooBindingField = BWFieldFactory.getInstance()"
                ".createSRAttributeBindingField(a, b, c, fooLabel);\n")
        result = _fix_binding_field_layout(code)
        self.assertNotIn("refreshAvailableItems", result)
        self.assertIn(_LAYOUT_LINE.format(name="fooBindingField"), result)

    def test_plain_text_unchanged(self):
        self.assertEqual(_fix_binding_field_layout("hello\nworld\n"), "hello\nworld\n")


class WriteWizardBranchesTest(unittest.TestCase):
    def test_float_double_decimal_and_other_scalar_defaults(self):
        resource = SharedResource(name="Conn", display_name="Conn", fields=[
            Field(name="ratio", type="float"),
            Field(name="score", type="double", default="1.5"),
            Field(name="amount", type="decimal"),
            Field(name="price", type="decimal", default="9.99"),
            Field(name="timeout", type="int"),
            Field(name="retries", type="int", default="3"),
            Field(name="flag", type="boolean", default="TRUE"),
            Field(name="baseUrl", type="string"),
            Field(name="note", type="string", default="hi"),
            Field(name="tags", type="array", fields=[Field(name="label")]),
        ])
        with tempfile.TemporaryDirectory() as td:
            wizard_dir = Path(td)
            _write_wizard(resource, pkg="com.example.conn", name="Conn", lower="conn",
                          ns="http://x/conn", file_ext="connResource",
                          wizard_pkg="com.example.conn.design.wizard",
                          wizard_dir=wizard_dir)
            text = (wizard_dir / "ConnWizard.java").read_text()
        for snippet in ("connection.setRatio(0.0);",
                        "connection.setScore(1.5);",
                        'connection.setAmount(new BigDecimal("0"));',
                        'connection.setPrice(new BigDecimal("9.99"));',
                        "connection.setTimeout(30000);",
                        "connection.setRetries(3);",
                        "connection.setFlag(true);",
                        'connection.setBaseUrl("http://localhost:8080");',
                        'connection.setNote("hi");'):
            self.assertIn(snippet, text)
        self.assertNotIn("setTags", text)


class ScalarRuleBranchesTest(unittest.TestCase):
    def setUp(self):
        self.group = [
            Field(name="mode", type="string", enum=["a", "b"]),
            Field(name="flag", type="boolean"),
            Field(name="count", type="int"),
            Field(name="upload", type="string", control="file"),
            Field(name="ref", type="string", resource_type="{http://x}T"),
            Field(name="kv", type="string", control="keyvalue"),
            Field(name="plain", type="string"),
            Field(name="enumf", type="string", enum=["x"]),
            Field(name="filef", type="file"),
            Field(name="resf", type="string", resource_type="{http://x}T"),
            Field(name="kvf", type="string", control="keyvalue"),
            Field(name="amount", type="decimal"),
            Field(name="choice", type="string", enum=["x"], module_property=False),
        ]

    def _update(self, field, mode, rule):
        vis_updates = []
        controllers = set()
        sr_sections._scalar_rule_update(field, mode, rule, "_v", self.group,
                                        vis_updates=vis_updates,
                                        controller_widgets=controllers)
        rendered = render_statements(tuple(vis_updates), level=2)
        return rendered, controllers, vis_updates

    def test_missing_and_resource_controllers_produce_no_update(self):
        plain = self.group[6]
        for controller in ("nope", "ref", "kv"):
            rendered, controllers, vis = self._update(
                plain, "visible", VisibilityRule(field=controller, equals="a"))
            self.assertEqual(vis, [], controller)
            self.assertEqual(controllers, set(), controller)
            self.assertEqual(rendered, "", controller)

    def test_keyvalue_target_registers_controller_but_appends_nothing(self):
        _rendered, controllers, vis = self._update(
            self.group[10], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertEqual(controllers, {("modeCombo", "modify")})
        self.assertEqual(vis, [])

    def test_empty_rule_registers_controller_but_appends_nothing(self):
        _rendered, controllers, vis = self._update(
            self.group[6], "visible", VisibilityRule(field="mode"))
        self.assertEqual(controllers, {("modeCombo", "modify")})
        self.assertEqual(vis, [])

    def test_plain_string_field_uses_row_and_binding_label(self):
        rendered, _c, _v = self._update(
            self.group[6], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn('boolean _v = "a".equals(modeCombo.getText());', rendered)
        self.assertIn("plainBindingField.getFieldLabel().setVisible(_v)", rendered)
        self.assertIn("plainRow", rendered)

    def test_enum_and_file_module_fields_use_cell(self):
        rendered, _c, _v = self._update(
            self.group[7], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn("enumfCell", rendered)
        rendered, _c, _v = self._update(
            self.group[8], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn("filefCell", rendered)

    def test_resource_field_uses_row_and_link_label_when_required(self):
        rendered, _c, _v = self._update(
            self.group[9], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn("resfRow", rendered)
        rendered, _c, _v = self._update(
            self.group[9], "required", VisibilityRule(field="mode", equals="a"))
        self.assertIn('resfLink.setText(_v ? "Resf *" : "Resf")', rendered)

    def test_decimal_and_non_module_enum_fall_back_to_target(self):
        rendered, _c, _v = self._update(
            self.group[11], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn("amountRow", rendered)
        rendered, _c, _v = self._update(
            self.group[12], "visible", VisibilityRule(field="mode", equals="a"))
        self.assertIn("choiceCombo", rendered)

    def test_enabled_mode_uses_recursive_helper(self):
        rendered, _c, _v = self._update(
            self.group[6], "enabled", VisibilityRule(field="mode", equals="a"))
        self.assertIn("setEnabledRecursive(plainRow, _v)", rendered)

    def test_required_mode_marks_label(self):
        rendered, _c, _v = self._update(
            self.group[6], "required", VisibilityRule(field="mode", equals="a"))
        # Password fields have no getFieldLabel(); a null label falls back to the
        # row label, so the marker must be applied through that guard.
        self.assertIn('org.eclipse.swt.widgets.Label _plainLabel = '
                      'plainBindingField.getFieldLabel();', rendered)
        self.assertIn('_plainLabel = rowLabel(plainRow);', rendered)
        self.assertIn('_plainLabel.setText(_v ? "Plain *" : "Plain")', rendered)

    def test_boolean_controller_uses_selection_condition(self):
        rendered, controllers, _v = self._update(
            self.group[6], "visible", VisibilityRule(field="flag", equals="false"))
        self.assertIn("boolean _v = !((org.eclipse.swt.widgets.Button) "
                      "flagBindingField.getControls().get(0)).getSelection();", rendered)
        (widget, kind), = controllers
        self.assertEqual(kind, "selection")
        self.assertIn("flagBindingField.getControls().get(0)", widget)

    def test_int_and_file_controllers(self):
        rendered, controllers, _v = self._update(
            self.group[6], "visible", VisibilityRule(field="count", equals="3"))
        self.assertIn('boolean _v = "3".equals(((org.eclipse.swt.widgets.Spinner) '
                      'countBindingField.getControls().get(0)).getText());', rendered)
        self.assertEqual(len(controllers), 1)
        rendered, controllers, _v = self._update(
            self.group[6], "visible", VisibilityRule(field="upload", equals="x"))
        self.assertEqual(controllers, {("uploadText", "modify")})
        self.assertIn('boolean _v = "x".equals(uploadText.getText());', rendered)

    def test_combined_conditions_join_with_and(self):
        rendered, _c, _v = self._update(
            self.group[6], "visible",
            VisibilityRule(field="mode", equals="a", not_equals="b", in_values=["a", "c"]))
        self.assertIn('boolean _v = "a".equals(modeCombo.getText()) '
                      '&& !"b".equals(modeCombo.getText()) '
                      '&& java.util.Arrays.asList("a", "c").contains(modeCombo.getText());',
                      rendered)

    def test_rule_condition_selection_and_empty(self):
        selection = sr_sections._scalar_rule_condition(
            VisibilityRule(field="x", equals="true", not_equals="false"),
            Ref("r"), "selection")
        self.assertEqual(selection.render(), "r && r")
        self.assertIsNone(sr_sections._scalar_rule_condition(
            VisibilityRule(field="x"), Ref("r"), "modify"))
        in_values = sr_sections._scalar_rule_condition(
            VisibilityRule(field="x", in_values=["a"]), Ref("r"), "modify")
        self.assertEqual(in_values.render(), 'java.util.Arrays.asList("a").contains(r)')


if __name__ == "__main__":
    unittest.main()
