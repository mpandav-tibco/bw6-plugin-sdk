"""File, directory and datetime controls on activity properties."""

import tempfile
import textwrap
import unittest
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, unknown_keys
from palettekit.generator import render
from tests.bwenv import bw_home


def load_text(text: str):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(textwrap.dedent(text), encoding="utf8")
        return load(path)


def descriptor_with_properties(properties: str) -> str:
    properties = textwrap.indent(textwrap.dedent(properties).strip("\n"), "      ")
    return f"""\
palette:
  name: Pickers
  displayName: Pickers
  package: com.example.pickers
  namespace: http://ns.example.com/bw/palette/pickers
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
{properties}
    input:
      - {{ name: text, type: string }}
    output:
      - {{ name: reply, type: string }}
"""


PICKERS_DESCRIPTOR = """\
palette:
  name: Pickers
  displayName: Pickers
  package: com.example.pickers
  namespace: http://ns.example.com/bw/palette/pickers
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
      - { name: useConfig, label: Use Config, type: boolean, default: "true" }
      - name: configFile
        label: Config File
        type: string
        control: file
        fileExtensions: ["*.json", "*.xml"]
        fileDialogTitle: Choose configuration file
        tooltip: JSON or XML configuration.
        visibleWhen: { field: useConfig, equals: true }
      - name: plainFile
        label: Plain File
        control: file
        moduleProperty: false
      - name: workDir
        label: Working Directory
        control: directory
        fileDialogTitle: Choose working directory
      - name: runAt
        label: Run At
        type: string
        control: datetime
        default: "2026-01-01T09:00:00"
        tooltip: When the call runs.
        requiredWhen: { field: useConfig, equals: true }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""


def load_properties(properties: str):
    descriptor = load_text(descriptor_with_properties(properties))
    return {p.name: p for p in descriptor.activity.properties}


def render_section(text: str, td: Path) -> str:
    path = td / "palette.yaml"
    path.write_text(textwrap.dedent(text), encoding="utf8")
    descriptor = load(path)
    out = td / "ws"
    render(descriptor, out)
    return next(out.glob("**/CallGeneralSection.java")).read_text(encoding="utf8")


class PickerPropertyParsingTest(unittest.TestCase):
    def test_valid_picker_properties_parse(self):
        props = load_properties(textwrap.dedent("""\
            - name: configFile
              label: Config File
              control: file
              fileExtensions: ["*.json", "*.xml"]
              fileDialogTitle: Choose configuration file
            - { name: workDir, label: Working Directory, control: directory }
            - name: runAt
              label: Run At
              control: datetime
              default: "2026-01-01T09:00:00"
        """))
        config = props["configFile"]
        self.assertEqual(config.control, "file")
        self.assertEqual(config.file_extensions, ["*.json", "*.xml"])
        self.assertEqual(config.file_dialog_title, "Choose configuration file")
        self.assertTrue(config.module_property)
        work_dir = props["workDir"]
        self.assertEqual(work_dir.control, "directory")
        self.assertEqual(work_dir.file_extensions, [])
        self.assertEqual(work_dir.file_dialog_title, "")
        self.assertTrue(work_dir.module_property)
        run_at = props["runAt"]
        self.assertEqual(run_at.control, "datetime")
        self.assertEqual(run_at.default, "2026-01-01T09:00:00")
        # datetime cannot be a module property, so it defaults to false.
        self.assertFalse(run_at.module_property)

    def test_file_and_directory_accept_explicit_module_property_false(self):
        props = load_properties(
            "- { name: f, label: F, control: file, moduleProperty: false }\n"
            "- { name: d, label: D, control: directory, moduleProperty: false }")
        self.assertFalse(props["f"].module_property)
        self.assertFalse(props["d"].module_property)

    def test_datetime_rejects_module_property_true(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(
                "- { name: runAt, label: Run At, control: datetime, moduleProperty: true }")
        message = str(caught.exception)
        self.assertIn("runAt", message)
        self.assertIn("datetime", message)
        self.assertIn("moduleProperty", message)

    def test_picker_controls_require_string_type(self):
        for control in ("file", "directory", "datetime"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(
                        f"- {{ name: p, label: P, type: int, control: {control} }}")
                self.assertIn(control, str(caught.exception))

    def test_picker_controls_reject_enum(self):
        for control in ("file", "directory", "datetime"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(
                        f"- {{ name: p, label: P, control: {control}, enum: [A, B] }}")
                self.assertIn("enum", str(caught.exception))

    def test_picker_controls_reject_values_from(self):
        for control in ("file", "directory", "datetime"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - {{ name: src, label: Src }}
                        - {{ name: p, label: P, control: {control},
                            valuesFrom: {{ property: src }} }}
                        """))
                self.assertIn("valuesFrom", str(caught.exception))

    def test_file_extensions_only_for_file_control(self):
        for control in ("directory", "datetime", "text"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(
                        f'- {{ name: p, label: P, control: {control}, '
                        'fileExtensions: ["*.json"] }')
                self.assertIn("fileExtensions", str(caught.exception))

    def test_file_extensions_must_be_a_list_of_patterns(self):
        bad = [
            'fileExtensions: "*.json"',
            'fileExtensions: [""]',
            'fileExtensions: ["json"]',
            'fileExtensions: ["*.json "]',
            'fileExtensions: [1]',
        ]
        for entry in bad:
            with self.subTest(entry=entry):
                with self.assertRaises(ValueError) as caught:
                    load_properties(f"- {{ name: p, label: P, control: file, {entry} }}")
                self.assertIn("fileExtensions", str(caught.exception))

    def test_file_dialog_title_only_for_file_and_directory(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(
                "- { name: p, label: P, control: datetime, fileDialogTitle: When }")
        self.assertIn("fileDialogTitle", str(caught.exception))

    def test_picker_controls_reject_resource_references(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(textwrap.dedent("""\
                - name: p
                  label: P
                  control: file
                  resourceType: "{http://example.com/types}Target"
                """))
        self.assertIn("resource", str(caught.exception))

    def test_picker_controls_cannot_drive_rules(self):
        for control in ("file", "directory", "datetime"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - {{ name: picker, label: Picker, control: {control} }}
                        - {{ name: token, label: Token,
                            visibleWhen: {{ field: picker, equals: X }} }}
                        """))
                message = str(caught.exception)
                self.assertIn("'picker'", message)
                self.assertIn(control, message)
                self.assertIn("cannot drive a conditional rule", message)

    def test_supported_controllers_still_drive_picker_targets(self):
        props = load_properties(textwrap.dedent("""\
            - { name: flag, label: Flag, type: boolean }
            - name: configFile
              label: Config File
              control: file
              visibleWhen: { field: flag, equals: true }
            """))
        self.assertEqual(props["configFile"].visible_when.field, "flag")

    def test_schema_lists_picker_controls_and_keys(self):
        schema = descriptor_schema()
        control_enum = schema["$defs"]["property"]["properties"]["control"]["enum"]
        for control in ("file", "directory", "datetime"):
            self.assertIn(control, control_enum)
        prop_keys = schema["$defs"]["property"]["properties"]
        for key, expected in (
                ("fileExtensions", {"type": "array", "items": {"type": "string"}}),
                ("fileDialogTitle", {"type": "string"})):
            prop = prop_keys[key]
            self.assertEqual(
                {k: v for k, v in prop.items() if k != "description"}, expected, key)
            self.assertTrue(prop.get("description", "").strip(), key)

    def test_picker_keys_are_known_schema_keys(self):
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A",
                                "properties": [{"name": "p", "control": "file",
                                                "fileExtensions": ["*.json"],
                                                "fileDialogTitle": "Choose"}]}]}
        self.assertEqual(unknown_keys(data), [])


class PickerPropertyGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.section = render_section(PICKERS_DESCRIPTOR, cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_file_picker_uses_factory_with_filters_and_title(self):
        text = self.section
        self.assertIn("private com.tibco.bw.design.field.FilePickerField configFile;", text)
        self.assertIn(
            'configFile = BWFieldFactory.getInstance().createFilePickerField(configFileRow, '
            'new String[] {"*.json", "*.xml"}, "Choose configuration file");', text)
        self.assertIn('configFile.setToolTipText("JSON or XML configuration.");', text)

    def test_file_picker_supports_module_property_wrapping(self):
        text = self.section
        self.assertIn(
            "configFileField = BWFieldFactory.getInstance().createAttributeBindingField("
            "configFileRow, AttributeBindingField.getAllModes(), configFile, "
            "PropertyTypeQnameConstants.STRING_PRIMITIVE, false);", text)
        self.assertIn("getBindingManager().bind(configFileField, getInput(),", text)

    def test_plain_file_binds_the_picker_directly(self):
        text = self.section
        self.assertIn(
            'plainFile = BWFieldFactory.getInstance().createFilePickerField(parent, '
            'new String[] {}, "Plain File");', text)
        self.assertNotIn("plainFileField", text)
        self.assertIn("getBindingManager().bind(plainFile, getInput(),", text)

    def test_directory_picker_uses_factory_with_title(self):
        text = self.section
        self.assertIn(
            "private com.tibco.bw.design.field.DirectoryPickerField workDir;", text)
        self.assertIn(
            'workDir = BWFieldFactory.getInstance().createDirectoryPickerField(parent, '
            '"Choose working directory");', text)

    def test_datetime_uses_calender_time_with_manual_sync(self):
        text = self.section
        self.assertIn("private com.tibco.bw.design.field.CalenderTimeField runAt;", text)
        self.assertIn(
            "runAt = BWFieldFactory.getInstance().createCalenderTime(runAtRow);", text)
        # manual model<->widget sync, no attribute-binding wrapper, no direct bind
        self.assertIn("private void syncRunAtFromModel()", text)
        self.assertIn("private void storeRunAtToModel()", text)
        self.assertIn("syncRunAtFromModel();", text)
        self.assertIn("storeRunAtToModel();", text)
        self.assertNotIn("runAtField", text)
        self.assertNotIn("bind(runAt,", text)
        # ISO-8601 with seconds, empty model value means unset
        self.assertIn('java.time.format.DateTimeFormatter.ofPattern("yyyy-MM-dd\'T\'HH:mm:ss")',
                      text)
        self.assertIn("java.time.LocalDateTime.parse(", text)
        self.assertIn('runAt.setToolTipText', text)

    def test_picker_rule_targets_use_row_wrapping(self):
        text = self.section
        self.assertIn(
            "configFileRow = BWFieldFactory.getInstance().createComposite(parent, 2);", text)
        self.assertIn("configFileRow.setVisible(_v);", text)
        self.assertIn(
            "runAtRow = BWFieldFactory.getInstance().createComposite(parent, 2);", text)
        self.assertIn("runAtLabel.setText(", text)


BW_HOME = bw_home()


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class PickerPropertyCompileTest(unittest.TestCase):
    """The generated picker sections compile against real BW."""

    def test_generated_picker_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(PICKERS_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()
