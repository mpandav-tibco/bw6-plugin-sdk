"""Tests for driving BW's headless design console (bwdesign)."""

import io
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path, PurePosixPath
from unittest import mock

from palettekit.bwdesign import (
    BwDesignResult,
    DemoActivity,
    DemoApp,
    DemoInput,
    DemoResource,
    DemoResourceBinding,
    DemoResourceField,
    activity_type_id,
    configure_demo_process,
    configure_process_text,
    console_commands,
    console_script,
    console_value,
    demo_app_from_descriptor,
    error_lines,
    find_bwdesign,
    launcher_suffixes,
    materialize_demo_app,
    micro_version,
    palette_link_for,
    resource_text,
    run_console,
    sample_value,
    strip_ansi,
)
from palettekit.descriptor import (
    Activity,
    Descriptor,
    Field,
    Palette,
    Property,
    SharedResource,
)

ROOT = Path(__file__).resolve().parents[1]


def _descriptor(activities: list[Activity]) -> Descriptor:
    return Descriptor(
        palette=Palette(
            name="AcmeConnect",
            display_name="ACME Connect",
            package="com.acme.bw.connect",
            namespace="http://ns.acme.com/bw/palette/connect",
            version="1.2.3",
            provider="ACME Corp",
        ),
        activities=activities,
    )


def _leaf(name: str, value: str) -> DemoInput:
    return DemoInput(name, value=value)


def _encode_attr(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _bwp_text(activity: str = "FetchReport", type_id: str = "bw.tabtools.fetchreport",
              *, scalable: str = "true", value_attrs: str = 'Endpoint=""',
              signalin: bool = False) -> str:
    """A minimal MainProcess.bwp shaped like bwdesign's own output."""
    xslt = ('<?xml version="1.0" encoding="UTF-8"?> '
            '<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" '
            'xmlns:tns="http://example.com/x" version="2.0"> '
            f'<xsl:template name="{activity}-input" match="/"> '
            f'<tns:{activity}Input/></xsl:template> </xsl:stylesheet>')
    config = (f'<bwext:BWActivity activityTypeID="{type_id}">'
              '<activityConfig><properties name="config">'
              f'<type href="http://example.com/x#//{activity}"/>'
              f'<value {value_attrs} xsi:type="x:{activity}"/>'
              '</properties></activityConfig></bwext:BWActivity>')
    if signalin:
        body = ('<bpws:extensionActivity><tibex:receiveEvent '
                f'eventTimeout="60" name="{activity}" variable="{activity}">'
                '<bpws:targets><bpws:target linkName="TimerLink"/></bpws:targets>'
                f'<tibex:eventSource>{config}</tibex:eventSource>'
                '</tibex:receiveEvent></bpws:extensionActivity>')
    else:
        body = ('<bpws:extensionActivity>'
                f'<tibex:activityExtension inputVariable="{activity}-input" '
                f'name="{activity}" outputVariable="{activity}">'
                '<tibex:inputBindings><tibex:inputBinding '
                f'expression="{_encode_attr(xslt)}" '
                'expressionLanguage="urn:oasis:names:tc:wsbpel:2.0:sublang:xslt1.0"/>'
                f'</tibex:inputBindings><tibex:config>{config}</tibex:config>'
                '</tibex:activityExtension></bpws:extensionActivity>')
    if signalin:
        # bwdesign's shape for a Signal-In: the output variable typed by the
        # activity output element, and a tibex:Types section (the real file
        # also carries the activity schemas there).
        header = (f'<bpws:process name="demo.MainProcess" '
                  f'xmlns:ns1="http://example.com/palette/{activity}" '
                  'targetNamespace="http://xmlns.example.com/1">'
                  '<tibex:Types>'
                  f'<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
                  f'targetNamespace="http://example.com/palette/{activity}"/>'
                  '</tibex:Types>')
        variables = ('<bpws:variables>'
                     f'<bpws:variable element="ns1:{activity}Output" name="{activity}"/>'
                     '</bpws:variables>')
        return ('<?xml version="1.0" encoding="UTF-8"?>'
                f'{header}'
                f'<tibex:ProcessInfo scalable="{scalable}" singleton="true"/>'
                f'{variables}{body}</bpws:process>')
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<bpws:process name="demo.MainProcess" '
            'targetNamespace="http://xmlns.example.com/1">'
            f'<tibex:ProcessInfo scalable="{scalable}" singleton="true"/>'
            f'{body}</bpws:process>')


def _well_formed_bwp(text: str) -> str:
    """Add the root namespace declarations the minimal fixture omits."""
    return text.replace(
        "<bpws:process ",
        '<bpws:process '
        'xmlns:bpws="http://docs.oasis-open.org/wsbpel/2.0/process/executable" '
        'xmlns:tibex="http://www.tibco.com/bpel/2007/extensions" '
        'xmlns:bwext="http://tns.tibco.com/bw/model/core/bwext" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xmlns:x="http://example.com/x" ', 1)


def _write_executable(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


def _fake_bwdesign_body(app: str = "DemoToolsDemo", *, error: str = "") -> str:
    """A bwdesign stand-in that creates the module/application in -data."""
    lines = [
        'data=""',
        'while [ $# -gt 0 ]; do',
        '  case "$1" in',
        '    -data) data="$2"; shift 2;;',
        '    *) shift;;',
        '  esac',
        'done',
        'cat >/dev/null',
        (f'mkdir -p "$data/{app}/META-INF" "$data/{app}/Tests" '
         f'"$data/{app}.application/META-INF"'),
        (f"printf 'Manifest-Version: 1.0\\nBundle-SymbolicName: {app}\\n"
         f"Bundle-Version: 1.0.0.qualifier\\n"
         f"TIBCO-BW-ApplicationModule: META-INF/module.bwm\\n' "
         f'> "$data/{app}/META-INF/MANIFEST.MF"'),
        (f"printf 'Manifest-Version: 1.0\\nBundle-SymbolicName: {app}.application\\n"
         f"Bundle-Version: 1.0.0.qualifier\\n"
         f"TIBCO-BW-Application: META-INF/TIBCO.xml\\n' "
         f'> "$data/{app}.application/META-INF/MANIFEST.MF"'),
    ]
    if error:
        lines.append(f"echo '{error}'")
    lines.append('echo created')
    return "\n".join(lines) + "\n"


def _fake_workspace_body(app: str = "DemoApp") -> str:
    """A bwdesign stand-in that only creates projects in the -data workspace."""
    return (
        'data=""\n'
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in\n'
        '    -data) data="$2"; shift 2;;\n'
        '    *) shift;;\n'
        '  esac\n'
        'done\n'
        'cat >/dev/null\n'
        f'mkdir -p "$data/{app}/Tests" "$data/{app}.application"\n'
        'echo "created"\n'
    )


def _write_demo_descriptor(root: Path, *, demo: bool = False) -> Path:
    demo_line = "demo:\n  appDir: bwapp\n" if demo else ""
    path = root / "palette.yaml"
    path.write_text(
        "palette:\n"
        "  name: DemoTools\n"
        "  package: com.acme.bw.demotools\n"
        "  version: 1.0.0\n"
        f"{demo_line}"
        "activities:\n"
        "  - name: PriceOrder\n"
        "    input:\n"
        "      - { name: orderId, type: string }\n",
        encoding="utf-8")
    return path


class ActivityIdTest(unittest.TestCase):
    def test_type_id_matches_generated_plugin(self):
        self.assertEqual(activity_type_id("AcmeConnect", "LookupCustomer"),
                         "bw.acmeconnect.lookupcustomer")

    def test_micro_version(self):
        self.assertEqual(micro_version("1"), "1.0.0")
        self.assertEqual(micro_version("2.5"), "2.5.0")
        self.assertEqual(micro_version("1.2.3.qualifier"), "1.2.3")

    def test_sample_value_uses_default_then_type(self):
        self.assertEqual(sample_value("int", ""), "1")
        self.assertEqual(sample_value("string", "custom"), "custom")
        self.assertEqual(sample_value("boolean"), "true")

    def test_sample_value_by_control(self):
        self.assertEqual(sample_value("string", "", control="file"), "config.json")
        self.assertEqual(sample_value("string", "", control="directory"), "output")
        self.assertEqual(sample_value("string", "", control="datetime"),
                         "2026-01-15T10:30:00")
        self.assertEqual(sample_value("string", "", control="activityReference"),
                         "Timer")
        self.assertEqual(sample_value("string", "", options=("Fast", "Safe")), "Fast")
        # an explicit default still wins over the control sample
        self.assertEqual(sample_value("string", "given.json", control="file"),
                         "given.json")
        self.assertEqual(sample_value("string", "2024-02-02T00:00:00",
                                      control="datetime"), "2024-02-02T00:00:00")

    def test_console_value_quotes_spaces_and_quotes(self):
        self.assertEqual(console_value("plain"), "plain")
        self.assertEqual(console_value("two words"), '"two words"')
        self.assertEqual(console_value('say "hi"'), '"say \\"hi\\""')

    def test_console_value_rejects_control_characters(self):
        for value in ("line\nbreak", "line\rbreak", "tab\there",
                      "nul\x00", "escape\x1b", "delete\x7f"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                console_value(value)

    def test_newline_property_value_is_rejected(self):
        injected = ("ok\nsystem:createActivity DemoApp "
                    "demoapp.MainProcess bw.evil")
        app = DemoApp(name="DemoApp", activities=(DemoActivity(
            name="A", type_id="bw.x.a", properties=(("p", injected),)),))
        with self.assertRaises(ValueError):
            configure_process_text(_bwp_text(), app)

    def test_descriptor_newline_default_is_rejected(self):
        descriptor = _descriptor([Activity(
            name="A",
            properties=[Property(
                name="p", label="P",
                default="ok\nsystem:createActivity DemoApp "
                        "demoapp.MainProcess bw.evil")],
        )])
        app = demo_app_from_descriptor(descriptor)
        with self.assertRaises(ValueError):
            configure_process_text(_bwp_text("A", "bw.x.a"), app)

    def test_console_script_rejects_newline_in_command(self):
        with self.assertRaises(ValueError):
            console_script(["system:createActivity A B C\nexit"])

    def test_run_console_passes_absolute_workspace(self):
        # bwdesign runs with cwd = its bin dir, so a relative -data would
        # land in <BW>/bin/<relative> and collide across runs/examples.
        import palettekit.bwdesign as bwdesign_module
        seen = {}

        class FakeProc:
            returncode = 0

            def communicate(self, script, timeout=None):
                return "ok", None

        def fake_popen(argv, **kwargs):
            seen["argv"] = argv
            return FakeProc()

        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = Path.cwd()
            try:
                import os as _os
                _os.chdir(tmp)
                with mock.patch.object(bwdesign_module.subprocess, "Popen",
                                       side_effect=fake_popen):
                    result = run_console(Path("bwdesign"), ["x"],
                                         Path("relws"), timeout=5)
                expected = str((Path(tmp) / "relws").resolve())
            finally:
                _os.chdir(old_cwd)
        self.assertTrue(result.ok, result)
        self.assertEqual(seen["argv"][2], expected)
        self.assertTrue(Path(expected).is_absolute())

    def test_strip_ansi_and_error_lines(self):
        text = "\x1b[1m[ERROR]boom\x1b[m\nok\n[ERROR] second "
        self.assertEqual(strip_ansi(text), "[ERROR]boom\nok\n[ERROR] second ")
        self.assertEqual(error_lines(text), ("[ERROR]boom", "[ERROR] second"))

    def test_error_lines_recognises_bw_error_prefixes(self):
        lines = [
            "[ERROR] boom",
            "[SEVERE] bad",
            "ERROR com.tibco.bw.core - failed",
            "SEVERE: no workspace",
            "FATAL cannot continue",
            "!ENTRY org.eclipse.pde.core 4 0 2026-12-14 10:37:54.498",
            "!ENTRY org.eclipse.emf.ecore 2 0 2026-12-14 10:37:52.985",
            "[WARN] just a warning",
            "Build finished",
        ]
        text = "\n".join(lines)
        self.assertEqual(error_lines(text), (
            "[ERROR] boom",
            "[SEVERE] bad",
            "ERROR com.tibco.bw.core - failed",
            "SEVERE: no workspace",
            "FATAL cannot continue",
            "!ENTRY org.eclipse.pde.core 4 0 2026-12-14 10:37:54.498",
        ))


class DescriptorMetadataTest(unittest.TestCase):
    def test_demo_app_from_descriptor(self):
        descriptor = _descriptor([
            Activity(
                name="ReceiveEvent", kind="starter",
                properties=[Property(name="topic", label="Topic", default="demo")],
            ),
            Activity(
                name="TransformOrder", kind="sync",
                properties=[Property(name="strictMode", label="Strict", type="boolean",
                                      default="true")],
                input=[
                    Field(name="orderId", type="string"),
                    Field(name="items", type="array", item_name="item"),
                    Field(name="note", type="string", default="hello"),
                ],
                output=[Field(name="orderId", type="string")],
            ),
        ])
        app = demo_app_from_descriptor(descriptor)
        self.assertEqual(app.name, "AcmeConnectDemo")
        self.assertEqual(app.application, "AcmeConnectDemo.application")
        self.assertEqual(app.process_qname, "acmeconnectdemo.MainProcess")
        self.assertEqual(app.version, "1.2.3")
        self.assertEqual([a.type_id for a in app.activities],
                         ["bw.acmeconnect.receiveevent", "bw.acmeconnect.transformorder"])
        self.assertEqual(app.activities[0].properties, (("topic", "demo"),))
        # every field is populated: scalars as leaves, arrays as their
        # repeated itemName element (the itemType sample)
        self.assertEqual(app.activities[1].inputs, (
            _leaf("orderId", "value"),
            DemoInput("items", children=(_leaf("item", "value"),)),
            _leaf("note", "hello"),
        ))
        self.assertEqual(app.activities[1].outputs, ("orderId",))

    def test_samples_by_control_and_table_excluded(self):
        descriptor = _descriptor([Activity(
            name="RunShowcase", kind="sync",
            properties=[
                Property(name="configFile", label="Config File", control="file"),
                Property(name="workDir", label="Work Dir", control="directory"),
                Property(name="runAt", label="Run At", control="datetime"),
                Property(name="headers", label="Headers", control="table",
                         columns=[]),
                Property(name="target", label="Target",
                         control="activityReference"),
                Property(name="mode", label="Mode", enum=["Fast", "Safe"]),
            ],
            input=[Field(name="state", type="string", enum=["On", "Off"])],
        )])
        app = demo_app_from_descriptor(descriptor)
        # the table property is containment rows, not a scalar attribute: it
        # cannot be set as a sample value and is skipped (not required)
        self.assertEqual(app.activities[0].properties, (
            ("configFile", "config.json"),
            ("workDir", "output"),
            ("runAt", "2026-01-15T10:30:00"),
            ("target", "Timer"),
            ("mode", "Fast"),
        ))
        self.assertEqual(app.activities[0].inputs, (_leaf("state", "On"),))

    def test_resource_picker_gets_sample_shared_resource(self):
        descriptor = _descriptor([Activity(
            name="LookupCustomer", kind="sync",
            properties=[Property(name="apiConnection", label="API Connection",
                                 resource="ApiConnection")],
        )])
        descriptor.shared_resources = [SharedResource(
            name="ApiConnection", display_name="API Connection",
            fields=[Field(name="host", type="string", default="localhost"),
                    Field(name="port", type="int", default="8080")])]
        app = demo_app_from_descriptor(descriptor)
        qname = ("{http://ns.acme.com/bw/palette/connect"
                 "/sharedresource/apiconnection}ApiConnection")
        self.assertEqual(app.resources, (DemoResource(
            name="ApiConnection", type_qname=qname,
            file_extension="apiconnectionResource",
            fields=(DemoResourceField(name="host", value="localhost"),
                    DemoResourceField(name="port", value="8080",
                                      type_name="int")),),))
        activity = app.activities[0]
        self.assertEqual(activity.properties,
                         (("apiConnection", "apiConnectionProperty"),))
        self.assertEqual(activity.resource_bindings, (
            DemoResourceBinding(variable="apiConnectionProperty",
                                resource="ApiConnection", type_qname=qname),))

    def test_resource_property_variable_is_shared_across_activities(self):
        descriptor = _descriptor([
            Activity(name="First", properties=[
                Property(name="connection", label="Connection",
                         resource="ApiConnection")]),
            Activity(name="Second", properties=[
                Property(name="connection", label="Connection",
                         resource="ApiConnection")]),
        ])
        descriptor.shared_resources = [SharedResource(
            name="ApiConnection", display_name="API Connection")]
        app = demo_app_from_descriptor(descriptor)
        self.assertEqual(len(app.resources), 1)
        variables = [activity.resource_bindings[0].variable
                     for activity in app.activities]
        self.assertEqual(variables, ["connectionProperty", "connectionProperty"])

    def test_external_resource_type_gets_minimal_instance(self):
        qname = ("{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models"
                 "/sslclient}SSLClientConfiguration")
        descriptor = _descriptor([Activity(
            name="SecureCall",
            properties=[Property(name="sslClient", label="SSL Client",
                                 resource_type=qname)],
        )])
        app = demo_app_from_descriptor(descriptor)
        self.assertEqual(app.resources, (DemoResource(
            name="SSLClientConfiguration", type_qname=qname,
            file_extension="sslClientResource"),))


class ConfigureProcessTextTest(unittest.TestCase):
    def _app(self, activity: DemoActivity) -> DemoApp:
        return DemoApp(name="DemoApp", activities=(activity,))

    def _fetch(self, **kwargs) -> DemoActivity:
        return DemoActivity(name="FetchReport",
                            type_id="bw.tabtools.fetchreport", **kwargs)

    def _xslt(self, text: str) -> str:
        import html as _html
        import re as _re
        match = _re.search(r'expression="([^"]*)"', text)
        self.assertIsNotNone(match)
        return _html.unescape(match.group(1))

    def test_properties_become_value_attributes(self):
        app = self._app(self._fetch(properties=(
            ("endpoint", "https://x?a=1&b=<2>"), ("traceFile", "trace.log"))))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn('Endpoint="https://x?a=1&amp;b=&lt;2&gt;"', text)
        self.assertIn('TraceFile="trace.log"', text)

    def test_simple_input_becomes_value_of(self):
        app = self._app(self._fetch(inputs=(_leaf("reportId", "R-1"),)))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn("<tns:FetchReportInput><reportId>"
                      "<xsl:value-of select=\"'R-1'\"/></reportId>"
                      "</tns:FetchReportInput>", self._xslt(text))

    def test_input_value_with_apostrophe(self):
        app = self._app(self._fetch(inputs=(_leaf("reportId", "it's"),)))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn('select="&quot;it\'s&quot;"', self._xslt(text))

    def test_input_value_with_both_quotes_uses_concat(self):
        app = self._app(self._fetch(inputs=(_leaf("reportId", "a'b\"c"),)))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn("concat(", self._xslt(text))

    def _app_with_inputs(self, *fields: Field) -> DemoApp:
        return demo_app_from_descriptor(_descriptor([
            Activity(name="FetchReport", kind="sync", input=list(fields)),
        ]))

    def _input_xslt(self, *fields: Field) -> str:
        app = self._app_with_inputs(*fields)
        return self._xslt(configure_process_text(
            _bwp_text("FetchReport", "bw.acmeconnect.fetchreport"), app))

    def test_object_input_nests_its_children(self):
        xslt = self._input_xslt(Field(name="customer", type="object", fields=[
            Field(name="customerId", type="string"),
            Field(name="segment", type="string", enum=["GOLD", "SILVER"]),
        ]))
        self.assertIn("<customer><customerId>"
                      "<xsl:value-of select=\"'value'\"/></customerId>"
                      "<segment><xsl:value-of select=\"'GOLD'\"/></segment>"
                      "</customer>", xslt)

    def test_array_input_repeats_its_item_name(self):
        xslt = self._input_xslt(
            Field(name="tags", type="array", item_name="tag", item_type="string"))
        self.assertIn("<tags><tag><xsl:value-of select=\"'value'\"/>"
                      "</tag></tags>", xslt)

    def test_array_of_objects_nests_item_fields(self):
        xslt = self._input_xslt(Field(
            name="items", type="array", item_name="item", fields=[
                Field(name="sku", type="string"),
                Field(name="quantity", type="int"),
            ]))
        self.assertIn("<items><item><sku>"
                      "<xsl:value-of select=\"'value'\"/></sku>", xslt)
        # a typed leaf uses the XSD constructor, not an untyped string
        self.assertIn("<quantity><xsl:value-of "
                      "xmlns:xs=\"http://www.w3.org/2001/XMLSchema\" "
                      "select=\"xs:int('1')\"/></quantity>", xslt)

    def test_nested_composites_recurse(self):
        xslt = self._input_xslt(Field(name="order", type="object", fields=[
            Field(name="lines", type="array", item_name="line", fields=[
                Field(name="product", type="object", fields=[
                    Field(name="sku", type="string"),
                ]),
            ]),
        ]))
        self.assertIn("<order><lines><line><product><sku>"
                      "<xsl:value-of select=\"'value'\"/></sku>"
                      "</product></line></lines></order>", xslt)

    def test_optional_fields_are_populated_too(self):
        xslt = self._input_xslt(Field(name="note", type="string", optional=True))
        self.assertIn("<note><xsl:value-of select=\"'value'\"/></note>", xslt)

    def test_xsd_required_inputs_fill_empty_binding(self):
        # A dynamic schema has no descriptor input fields, but the process's
        # own XSD declares required elements: an empty binding fails bwdesign
        # validation (TIBCO-BW-DT-VALIDATION-500006).
        types = (
            '<tibex:Types>'
            '<xsd:schema targetNamespace="http://example.com/palette/FetchReport" '
            'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
            'xmlns:tns="http://example.com/palette/FetchReport">'
            '<xsd:simpleType name="SegmentType"><xsd:restriction base="xsd:string">'
            '<xsd:enumeration value="GOLD"/></xsd:restriction></xsd:simpleType>'
            '<xsd:complexType name="CustomerType"><xsd:sequence>'
            '<xsd:element name="customerId" type="xsd:string"/>'
            '<xsd:element name="segment" type="tns:SegmentType"/>'
            '<xsd:element name="count" type="xsd:int"/>'
            '</xsd:sequence></xsd:complexType>'
            '<xsd:element name="FetchReportInput"><xsd:complexType><xsd:sequence>'
            '<xsd:element name="orderId" type="xsd:string"/>'
            '<xsd:element name="customer" type="tns:CustomerType"/>'
            '<xsd:element name="note" type="xsd:string" minOccurs="0"/>'
            '</xsd:sequence></xsd:complexType></xsd:element>'
            '</xsd:schema></tibex:Types>')
        text = _well_formed_bwp(
            _bwp_text().replace("</bpws:process>", types + "</bpws:process>"))
        xslt = self._xslt(configure_process_text(text, self._app(self._fetch())))
        self.assertIn("<orderId><xsl:value-of select=\"'value'\"/></orderId>", xslt)
        self.assertIn("<customer><customerId>", xslt)
        self.assertIn("<segment><xsl:value-of select=\"'GOLD'\"/></segment>", xslt)
        self.assertIn("xs:int('1')", xslt)
        self.assertNotIn("<note>", xslt)  # optional elements stay out

    def test_xsd_inputs_merge_with_descriptor_fields(self):
        types = (
            '<tibex:Types>'
            '<xsd:schema targetNamespace="http://example.com/palette/FetchReport" '
            'xmlns:xsd="http://www.w3.org/2001/XMLSchema">'
            '<xsd:element name="FetchReportInput"><xsd:complexType><xsd:sequence>'
            '<xsd:element name="reportId" type="xsd:string"/>'
            '<xsd:element name="count" type="xsd:int"/>'
            '</xsd:sequence></xsd:complexType></xsd:element>'
            '</xsd:schema></tibex:Types>')
        text = _well_formed_bwp(
            _bwp_text().replace("</bpws:process>", types + "</bpws:process>"))
        app = self._app(self._fetch(inputs=(_leaf("reportId", "R-1"),)))
        xslt = self._xslt(configure_process_text(text, app))
        # the descriptor's value wins; the missing required element is added
        self.assertIn("<reportId><xsl:value-of select=\"'R-1'\"/></reportId>", xslt)
        self.assertIn("xs:int('1')", xslt)

    def test_invalid_nested_node_name_is_rejected(self):
        app = self._app(self._fetch(inputs=(
            DemoInput("items", children=(DemoInput("bad name", value="x"),)),)))
        with self.assertRaises(ValueError):
            configure_process_text(_bwp_text(), app)

    def test_demo_tools_descriptor_inputs_end_to_end(self):
        from palettekit import descriptor as descmod
        descriptor = descmod.load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        app = demo_app_from_descriptor(descriptor)
        activity = next(a for a in app.activities if a.name == "PriceOrder")
        xslt = self._xslt(configure_process_text(
            _bwp_text("PriceOrder", activity.type_id), app))
        # required composites are present with their nested shape
        self.assertIn("<customer><customerId>", xslt)
        self.assertIn("<items><item><sku>", xslt)
        self.assertIn("<shipping><country>", xslt)
        # optional fields are populated too, so the demo exercises more
        self.assertIn("<discountCode>", xslt)
        self.assertIn("<express>", xslt)
        # typed leaves are constructed, or bwdesign rejects the mapping
        self.assertIn("xs:int('1')", xslt)
        self.assertIn("xs:decimal('1.0')", xslt)
        self.assertIn("xs:boolean('true')", xslt)

    def test_unknown_activity_type_is_an_error(self):
        app = self._app(DemoActivity(name="Nope", type_id="bw.x.nope",
                                     properties=(("p", "v"),)))
        with self.assertRaises(ValueError):
            configure_process_text(_bwp_text(), app)

    def test_newline_input_value_is_rejected(self):
        app = self._app(self._fetch(inputs=(_leaf("reportId", "a\nb"),)))
        with self.assertRaises(ValueError):
            configure_process_text(_bwp_text(), app)

    def test_signalin_gets_single_appnode_and_conversation(self):
        activity = DemoActivity(name="SignalReceived",
                                type_id="bw.signaltools.signalreceived",
                                kind="signalin",
                                properties=(("signalName", "orders"),))
        app = self._app(activity)
        text = _bwp_text("SignalReceived", "bw.signaltools.signalreceived",
                         value_attrs="", signalin=True)
        text = configure_process_text(text, app)
        self.assertIn('scalable="false"', text)
        self.assertIn('set="Conversation"', text)
        self.assertIn('SignalName="orders"', text)
        # idempotent: a second pass does not stack another correlation
        again = configure_process_text(text, app)
        self.assertEqual(again.count('set="Conversation"'), 1)

    def test_signalin_gets_conversation_set_property_and_alias(self):
        # The correlation element alone is not runnable: the BW compiler
        # resolves the Conversation set on the process (scopeId), needs the
        # Key property definition registered from a WSDL definition in
        # tibex:Types, and needs a property alias so an emitted event
        # matches the waiting Signal-In (verified on BW 6.13 headless).
        activity = DemoActivity(name="SignalReceived",
                                type_id="bw.signaltools.signalreceived",
                                kind="signalin",
                                properties=(("signalName", "orders"),))
        app = self._app(activity)
        text = _bwp_text("SignalReceived", "bw.signaltools.signalreceived",
                         value_attrs="", signalin=True)
        text = configure_process_text(text, app)
        self.assertIn('<bpws:correlationSets xmlns:pfx="http://xmlns.example.com/1">'
                      '<bpws:correlationSet name="Conversation" '
                      'properties="pfx:Key"/></bpws:correlationSets>', text)
        self.assertIn('targetNamespace="http://xmlns.example.com/1"', text)
        self.assertIn('<vprop:property name="Key" type="xsd:string"/>', text)
        self.assertIn('<vprop:propertyAlias propertyName="pfx:Key" '
                      'element="signalreceivedout:SignalReceivedOutput">', text)
        self.assertIn('queryLanguage="urn:oasis:names:tc:wsbpel:2.0:sublang:xpath2.0"',
                      text)
        self.assertIn('>"true"</vprop:query>', text)
        self.assertIn('xmlns:signalreceivedout="http://example.com/palette/SignalReceived"',
                      text)
        # definitions land inside tibex:Types, the set after bpws:variables
        self.assertLess(text.index("wsdl:definitions"), text.index("</tibex:Types>"))
        self.assertLess(text.index("</bpws:variables>"),
                        text.index("<bpws:correlationSets"))
        # idempotent: no stacked sets, definitions or aliases on a second pass
        again = configure_process_text(text, app)
        self.assertEqual(again.count("<bpws:correlationSets"), 1)
        self.assertEqual(again.count("<wsdl:definitions"), 1)
        self.assertEqual(again.count("<vprop:propertyAlias"), 1)

    def test_multiple_signalins_share_one_set_with_one_alias_each(self):
        first = DemoActivity(name="SignalReceived",
                             type_id="bw.signaltools.signalreceived",
                             kind="signalin")
        second = DemoActivity(name="OtherSignal",
                              type_id="bw.signaltools.othersignal",
                              kind="signalin")
        app = DemoApp(name="DemoApp", activities=(first, second))
        text = _bwp_text("SignalReceived", "bw.signaltools.signalreceived",
                         value_attrs="", signalin=True)
        # a second Signal-In body + output variable, as bwdesign would emit
        extra = ('<bpws:extensionActivity><tibex:receiveEvent '
                 'eventTimeout="60" name="OtherSignal" variable="OtherSignal">'
                 '<tibex:eventSource>'
                 '<bwext:BWActivity activityTypeID="bw.signaltools.othersignal">'
                 '<activityConfig><properties name="config">'
                 '<value xsi:type="x:OtherSignal"/></properties>'
                 '</activityConfig></bwext:BWActivity></tibex:eventSource>'
                 '</tibex:receiveEvent></bpws:extensionActivity>')
        text = text.replace("</bpws:process>", extra + "</bpws:process>")
        text = text.replace(
            "</bpws:variables>",
            '<bpws:variable element="ns1:OtherSignalOutput" name="OtherSignal"/>'
            "</bpws:variables>")
        text = configure_process_text(text, app)
        self.assertEqual(text.count("<bpws:correlationSets"), 1)
        self.assertEqual(text.count('<vprop:property name="Key"'), 1)
        self.assertEqual(text.count("<vprop:propertyAlias"), 2)
        self.assertIn('element="signalreceivedout:SignalReceivedOutput"', text)
        self.assertIn('element="othersignalout:OtherSignalOutput"', text)

    def test_signalin_without_output_variable_gets_no_alias(self):
        # No resolvable output element: set and property are still written
        # (the process compiles and waits), only the alias is skipped.
        activity = DemoActivity(name="SignalReceived",
                                type_id="bw.signaltools.signalreceived",
                                kind="signalin")
        app = self._app(activity)
        text = _bwp_text("SignalReceived", "bw.signaltools.signalreceived",
                         value_attrs="", signalin=True)
        text = text.replace('element="ns1:SignalReceivedOutput"', 'element="ns1:Other"')
        text = configure_process_text(text, app)
        self.assertIn("<bpws:correlationSets", text)
        self.assertIn('<vprop:property name="Key" type="xsd:string"/>', text)
        self.assertNotIn("vprop:propertyAlias", text)

    def test_missing_fault_element_is_added_inline(self):
        # bwdesign references <Activity>Fault in its activityerror schema;
        # palettes without fault fields define no such element, which the
        # runtime cannot resolve.  The demo adds an empty inline definition.
        segment = ('<tibex:Types>'
                   '<xsd:schema targetNamespace="http://ns.acme.com/bw/palette/tabtools/FetchReport" '
                   'xmlns:xsd="http://www.w3.org/2001/XMLSchema">'
                   '<xsd:element name="FetchReportInput"/></xsd:schema>'
                   '<schema targetNamespace="http://tns.tibco.com/bw/palette/internal/activityerror+bw.tabtools.fetchreport" '
                   'xmlns:Q1="http://ns.acme.com/bw/palette/tabtools/FetchReport">'
                   '<element ref="Q1:FetchReportFault"/></schema></tibex:Types>')
        text = _bwp_text().replace("</bpws:process>", segment + "</bpws:process>")
        app = self._app(self._fetch())
        configured = configure_process_text(text, app)
        self.assertIn('<xsd:element name="FetchReportFault">', configured)
        again = configure_process_text(configured, app)
        self.assertEqual(again.count('name="FetchReportFault"'), 1)

    def test_existing_fault_element_is_kept(self):
        segment = ('<tibex:Types>'
                   '<xsd:schema targetNamespace="http://ns.acme.com/bw/palette/tabtools/FetchReport" '
                   'xmlns:xsd="http://www.w3.org/2001/XMLSchema">'
                   '<xsd:element name="FetchReportFault"/></xsd:schema>'
                   '<schema targetNamespace="http://tns.tibco.com/bw/palette/internal/activityerror+bw.tabtools.fetchreport" '
                   'xmlns:Q1="http://ns.acme.com/bw/palette/tabtools/FetchReport">'
                   '<element ref="Q1:FetchReportFault"/></schema></tibex:Types>')
        text = _bwp_text().replace("</bpws:process>", segment + "</bpws:process>")
        configured = configure_process_text(text, self._app(self._fetch()))
        self.assertEqual(configured.count('name="FetchReportFault"'), 1)

    def test_non_signalin_process_stays_scalable(self):
        app = self._app(self._fetch(properties=(("endpoint", "x"),)))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn('scalable="true"', text)
        self.assertNotIn("Conversation", text)
        self.assertNotIn("correlationSets", text)
        self.assertNotIn("wsdl:definitions", text)

    def test_configure_demo_process_edits_bwp_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "DemoApp"
            bwp = module / "Processes" / "demoapp" / "MainProcess.bwp"
            bwp.parent.mkdir(parents=True)
            app = self._app(self._fetch(inputs=(_leaf("reportId", "R-9"),)))
            raw = _bwp_text().replace("><", ">\r\n<")
            bwp.write_bytes(raw.encode("utf-8"))
            result = configure_demo_process(app, module)
            self.assertEqual(result, bwp)
            data = bwp.read_bytes()
            self.assertIn(b"R-9", data)
            self.assertIn(b"\r\n", data)  # original line endings preserved

    def test_resource_property_adds_process_variable(self):
        qname = ("{http://ns.acme.com/bw/palette/connect"
                 "/sharedresource/apiconnection}ApiConnection")
        activity = self._fetch(
            properties=(("apiConnection", "apiConnectionProperty"),),
            resource_bindings=(DemoResourceBinding(
                variable="apiConnectionProperty", resource="ApiConnection",
                type_qname=qname),))
        app = DemoApp(name="DemoApp", package="demo", activities=(activity,))
        text = configure_process_text(_bwp_text(), app)
        self.assertIn('<bpws:variable name="apiConnectionProperty"', text)
        self.assertIn(f'sca-bpel:sharedResourceType="{qname}"', text)
        self.assertIn("<bpws:literal>demo.ApiConnection</bpws:literal>", text)
        self.assertIn('ApiConnection="apiConnectionProperty"', text)
        # idempotent: a second pass does not declare the variable twice
        again = configure_process_text(text, app)
        self.assertEqual(again.count('name="apiConnectionProperty"'), 1)

    def test_configure_demo_process_writes_shared_resource(self):
        qname = ("{http://ns.acme.com/bw/palette/connect"
                 "/sharedresource/apiconnection}ApiConnection")
        resource = DemoResource(
            name="ApiConnection", type_qname=qname,
            file_extension="apiconnectionResource",
            fields=(DemoResourceField(name="host", value="localhost"),
                    DemoResourceField(name="credentials", children=(
                        DemoResourceField(name="user", value="admin"),))))
        activity = self._fetch(
            properties=(("apiConnection", "apiConnectionProperty"),),
            resource_bindings=(DemoResourceBinding(
                variable="apiConnectionProperty", resource="ApiConnection",
                type_qname=qname),))
        app = DemoApp(name="DemoApp", package="demo", activities=(activity,),
                      resources=(resource,))
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "DemoApp"
            bwp = module / "Processes" / "demoapp" / "MainProcess.bwp"
            bwp.parent.mkdir(parents=True)
            bwp.write_text(_bwp_text(), encoding="utf-8")
            configure_demo_process(app, module)
            resource_file = (module / "Resources" / "demo"
                             / "ApiConnection.apiconnectionResource")
            self.assertTrue(resource_file.is_file())
            text = resource_file.read_text(encoding="utf-8")
            self.assertIn('name="demo.ApiConnection"', text)
            self.assertIn('type="apiconnection:ApiConnection"', text)
            self.assertIn('host="localhost"', text)
            self.assertIn('user="admin"', text)
            self.assertIn("sharedResourceType=", bwp.read_text(encoding="utf-8"))

    def test_resource_text_nests_composite_fields(self):
        text = resource_text(DemoResource(
            name="Client", type_qname="{http://example.com/client}Client",
            file_extension="clientResource",
            fields=(DemoResourceField(name="tags", value="one", many=True),
                    DemoResourceField(name="identity", children=(
                        DemoResourceField(name="user", value="admin"),)))), "demo")
        self.assertIn("<tags>one</tags>", text)
        self.assertIn('xmi:id="_Client_identity_1"', text)
        self.assertIn('user="admin"', text)

    def test_configure_demo_process_without_bwp_is_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / "DemoApp"
            module.mkdir()
            self.assertIsNone(
                configure_demo_process(self._app(self._fetch()), module))


class MaterializeTwoPhaseTest(unittest.TestCase):
    def test_materialize_configures_between_create_and_validate(self):
        app = DemoApp(name="DemoApp", activities=(DemoActivity(
            name="FetchReport", type_id="bw.tabtools.fetchreport",
            inputs=(_leaf("reportId", "R-7"),)),))
        calls: list[list[str]] = []
        seen_at_validate: list[str] = []

        def fake_run(bwdesign, commands, workspace, *, timeout=900):
            workspace = Path(workspace)
            calls.append(list(commands))
            if len(calls) == 1:
                bwp = (workspace / "DemoApp" / "Processes" / "demoapp"
                       / "MainProcess.bwp")
                bwp.parent.mkdir(parents=True, exist_ok=True)
                bwp.write_text(_bwp_text(), encoding="utf-8")
                (workspace / "DemoApp.application").mkdir(
                    parents=True, exist_ok=True)
            else:
                bwp = (workspace / "DemoApp" / "Processes" / "demoapp"
                       / "MainProcess.bwp")
                seen_at_validate.append(bwp.read_text(encoding="utf-8"))
            return BwDesignResult(returncode=0, output="ok", workspace=workspace)

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("palettekit.bwdesign.run_console",
                           side_effect=fake_run):
            build = materialize_demo_app(app, Path(tmp) / "ws",
                                         Path("bwdesign"), timeout=5)
        self.assertTrue(build.ok, build)
        self.assertEqual(calls[1], ["system:validate DemoApp"])
        self.assertNotIn("configureActivity", " ".join(calls[0]))
        self.assertIn("R-7", seen_at_validate[0])

    def test_materialize_clears_stale_projects_and_retries_validation(self):
        app = DemoApp(name="DemoApp", activities=(DemoActivity(
            name="FetchReport", type_id="bw.tabtools.fetchreport",
            inputs=(_leaf("reportId", "R-7"),)),))
        calls: list[list[str]] = []
        stale_seen: list[bool] = []

        def fake_run(bwdesign, commands, workspace, *, timeout=900):
            workspace = Path(workspace)
            calls.append(list(commands))
            if len(calls) == 1:
                stale_seen.append((workspace / "DemoApp" / "keep.txt").exists())
                stale_seen.append((workspace / ".metadata").exists())
                bwp = (workspace / "DemoApp" / "Processes" / "demoapp"
                       / "MainProcess.bwp")
                bwp.parent.mkdir(parents=True, exist_ok=True)
                bwp.write_text(_bwp_text(), encoding="utf-8")
                (workspace / "DemoApp.application").mkdir(
                    parents=True, exist_ok=True)
                return BwDesignResult(returncode=0, output="ok",
                                      workspace=workspace)
            if len(calls) == 2:  # first validation hangs (Eclipse deadlock)
                return BwDesignResult(returncode=None, output="",
                                      timed_out=True, workspace=workspace)
            return BwDesignResult(returncode=0, output="ok", workspace=workspace)

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("palettekit.bwdesign.run_console",
                           side_effect=fake_run):
            stale = Path(tmp) / "ws" / "DemoApp" / "keep.txt"
            stale.parent.mkdir(parents=True)
            stale.write_text("previous run", encoding="utf-8")
            (Path(tmp) / "ws" / ".metadata").mkdir()
            build = materialize_demo_app(app, Path(tmp) / "ws",
                                         Path("bwdesign"), timeout=5)
        self.assertEqual(stale_seen, [False, False])
        self.assertTrue(build.ok, build)
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls[1], calls[2])


class ConsoleCommandsTest(unittest.TestCase):
    def _app(self, *activities: DemoActivity, **kwargs) -> DemoApp:
        return DemoApp(name="DemoApp", activities=tuple(activities), **kwargs)

    def test_sync_activity_gets_timer_starter_and_link(self):
        app = self._app(DemoActivity(
            name="TransformOrder", type_id="bw.acmeconnect.transformorder",
            properties=(("strictMode", "false"),),
            inputs=(_leaf("orderId", "ORD 1"),),
        ))
        commands = console_commands(app)
        self.assertEqual(commands[0],
                         "system:createBWApplicationModule DemoApp MainProcess 1.0.0")
        self.assertIn("system:createActivity DemoApp demoapp.MainProcess "
                      "bw.generalactivities.timer", commands)
        self.assertIn("system:createActivity DemoApp demoapp.MainProcess "
                      "bw.acmeconnect.transformorder", commands)
        self.assertIn("system:linkActivity -c DemoApp demoapp.MainProcess "
                      "Timer TransformOrder", commands)
        # configureActivity/createTest* are not available in the headless
        # bwdesign profile (BW 6.13): properties and inputs are written into
        # the generated .bwp instead (see ConfigureProcessTextTest)
        self.assertFalse(any(c.startswith(("system:configureActivity",
                                             "createTest", "addInput",
                                             "addAssertion")) for c in commands))

    def test_starter_is_used_instead_of_timer(self):
        app = self._app(
            DemoActivity(name="TransformOrder", type_id="bw.acmeconnect.transformorder"),
            DemoActivity(name="ReceiveEvent", type_id="bw.acmeconnect.receiveevent",
                         kind="starter"),
        )
        commands = console_commands(app)
        self.assertNotIn("system:createActivity DemoApp demoapp.MainProcess "
                         "bw.generalactivities.timer", commands)
        # the starter is created first even when it is listed later
        self.assertLess(commands.index(
            "system:createActivity DemoApp demoapp.MainProcess bw.acmeconnect.receiveevent"),
            commands.index(
                "system:createActivity DemoApp demoapp.MainProcess bw.acmeconnect.transformorder"))
        self.assertIn("system:linkActivity -c DemoApp demoapp.MainProcess "
                      "ReceiveEvent TransformOrder", commands)

    def test_validate_and_export(self):
        app = self._app(DemoActivity(name="A", type_id="bw.x.a"))
        commands = console_commands(app, validate=True,
                                    export_to=PurePosixPath("/tmp/out dir"))
        self.assertIn("system:validate DemoApp", commands)
        self.assertIn('system:export -e DemoApp.application "/tmp/out dir"', commands)

    def test_console_script_ends_with_exit(self):
        self.assertEqual(console_script(["a", "b"]), "a\nb\nexit\n")
        self.assertEqual(console_script(["a", "exit"]), "a\nexit\n")
        self.assertEqual(console_script([]), "exit\n")


class DiscoveryTest(unittest.TestCase):
    def test_find_bwdesign_in_product_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = _write_executable(root / "bw" / "6.12" / "bin" / "bwdesign", "exit 0\n")
            self.assertEqual(find_bwdesign(root), exe)

    def test_find_bwdesign_at_home_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = _write_executable(root / "bin" / "bwdesign", "exit 0\n")
            self.assertEqual(find_bwdesign(root), exe)

    def test_find_bwdesign_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(find_bwdesign(Path(tmp)))

    def test_launcher_suffixes_prefer_platform(self):
        self.assertEqual(launcher_suffixes("nt"), (".exe", ".bat", ".cmd", ""))
        self.assertEqual(launcher_suffixes("posix"), ("", ".exe", ".bat", ".cmd"))

    def test_find_bwdesign_prefers_platform_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plain = _write_executable(root / "bin" / "bwdesign", "exit 0\n")
            exe = _write_executable(root / "bin" / "bwdesign.exe", "exit 0\n")
            expected = exe if os.name == "nt" else plain
            self.assertEqual(find_bwdesign(root), expected)

    def test_palette_link_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bw = root / "bw" / "6.12"
            (bw / "system").mkdir(parents=True)
            links = bw / "ext" / "palettes"
            links.mkdir(parents=True)
            link = links / "com.acme.bw.connect.acmeconnect.link"
            link.write_text("name=ACME Connect\nlocation=file:/tmp/palette/\n")
            self.assertEqual(palette_link_for(root, "AcmeConnect"), link)
            self.assertIsNone(palette_link_for(root, "NotThere"))


@unittest.skipIf(os.name == "nt", "fake bwdesign uses a POSIX shell script")
class RunConsoleTest(unittest.TestCase):
    def test_runs_commands_and_keeps_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(
                root / "bin" / "bwdesign",
                "while IFS= read -r line; do echo \"CMD:$line\"; done\n")
            workspace = root / "ws"
            result = run_console(bwdesign, ["system:create application A M"], workspace,
                                 timeout=30)
            self.assertTrue(result.ok, result)
            self.assertIn("CMD:system:create application A M", result.output)
            self.assertIn("CMD:exit", result.output)
            self.assertTrue((workspace / "bwdesign-commands.txt").is_file())
            self.assertTrue((workspace / "bwdesign-console.log").is_file())

    def test_console_errors_make_the_result_not_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign", "echo '[ERROR] boom'\n")
            result = run_console(bwdesign, ["x"], root / "ws", timeout=30)
            self.assertFalse(result.ok)
            self.assertEqual(result.errors, ("[ERROR] boom",))

    def test_timeout_kills_the_console(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign", "exec sleep 30\n")
            started = time.monotonic()
            result = run_console(bwdesign, ["x"], root / "ws", timeout=0.5)
            self.assertTrue(result.timed_out)
            self.assertLess(time.monotonic() - started, 10)

    def test_materialize_copies_workspace_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign",
                                         _fake_workspace_body())
            app = DemoApp(name="DemoApp", activities=(
                DemoActivity(name="A", type_id="bw.x.a"),))
            destination = root / "demo"
            build = materialize_demo_app(app, root / "ws", bwdesign,
                                         destination=destination, timeout=30)
            self.assertTrue(build.ok, build)
            self.assertTrue((destination / "DemoApp" / "Tests").is_dir())
            self.assertTrue((destination / "DemoApp.application").is_dir())

    def test_materialize_refuses_to_replace_existing_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign",
                                         _fake_workspace_body())
            app = DemoApp(name="DemoApp", activities=(
                DemoActivity(name="A", type_id="bw.x.a"),))
            destination = root / "demo"
            sentinel = destination / "DemoApp" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                materialize_demo_app(app, root / "ws", bwdesign,
                                     destination=destination, timeout=30)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")

            build = materialize_demo_app(app, root / "ws", bwdesign,
                                         destination=destination, timeout=30,
                                         replace=True)
            self.assertTrue(build.ok, build)
            self.assertFalse(sentinel.exists())
            self.assertTrue((destination / "DemoApp" / "Tests").is_dir())
            self.assertTrue((destination / "DemoApp.application").is_dir())


class GenerateDemoPreflightTest(unittest.TestCase):
    def test_missing_palette_link_fails_fast(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root)
            (root / "bw" / "6.12" / "system").mkdir(parents=True)
            _write_executable(root / "bin" / "bwdesign", "exit 0\n")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                rc = run_test_command(descriptor=descriptor, out=root / "build",
                                      bw_home=root, generate_demo=True)
            self.assertEqual(rc, 2)
            text = stdout.getvalue()
            self.assertIn("not installed", text)
            self.assertIn("palettekit install", text)
            self.assertFalse((root / "build" / "demo-bwapp").exists())


@unittest.skipIf(os.name == "nt", "fake bwdesign uses a POSIX shell script")
class GenerateDemoTest(unittest.TestCase):
    def _bw_home(self, root: Path, *, palette: str | None = "DemoTools",
                 body: str | None = None) -> Path:
        bw = root / "bw" / "6.12"
        (bw / "system").mkdir(parents=True)
        if palette is not None:
            links = bw / "ext" / "palettes"
            links.mkdir(parents=True)
            (links / f"com.acme.{palette.lower()}.link").write_text(
                f"name={palette}\n", encoding="utf-8")
        _write_executable(root / "bin" / "bwdesign",
                          body if body is not None else _fake_bwdesign_body())
        return root

    def _run(self, descriptor: Path, bw_home: Path, out: Path, *,
             demo_dir: Path | None = None,
             force: bool = False) -> tuple[int, str]:
        from palettekit.engine_test import run_test_command
        stdout = io.StringIO()
        with mock.patch("palettekit.engine.main", return_value=0), \
                redirect_stdout(stdout):
            rc = run_test_command(
                descriptor=descriptor, out=out, bw_home=bw_home,
                generate_demo=True, demo_dir=demo_dir, force=force)
        return rc, stdout.getvalue()

    def test_generate_demo_defaults_to_out_and_keeps_demo_app_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root, demo=True)
            source_demo = root / "bwapp"
            sentinel = source_demo / "DemoToolsDemo" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("keep", encoding="utf-8")
            out = root / "build"
            rc, text = self._run(descriptor, self._bw_home(root), out)
            self.assertEqual(rc, 0, text)
            self.assertTrue((out / "demo-bwapp" / "DemoToolsDemo").is_dir())
            self.assertTrue(
                (out / "demo-bwapp" / "DemoToolsDemo.application").is_dir())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            self.assertFalse((source_demo / "DemoToolsDemo.application").exists())

    def test_generate_demo_writes_to_explicit_demo_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root)
            explicit = root / "explicit-demo"
            rc, text = self._run(descriptor, self._bw_home(root),
                                 root / "build", demo_dir=explicit)
            self.assertEqual(rc, 0, text)
            self.assertTrue((explicit / "DemoToolsDemo").is_dir())
            self.assertFalse((root / "build" / "demo-bwapp").exists())

    def test_generate_demo_refuses_existing_target_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root)
            target = root / "build" / "demo-bwapp"
            sentinel = target / "DemoToolsDemo" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("keep", encoding="utf-8")
            rc, text = self._run(descriptor, self._bw_home(root), root / "build")
            self.assertNotEqual(rc, 0)
            self.assertIn("--force", text)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            self.assertFalse((target / "DemoToolsDemo.application").exists())

    def test_generate_demo_force_replaces_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root)
            target = root / "build" / "demo-bwapp"
            sentinel = target / "DemoToolsDemo" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("keep", encoding="utf-8")
            rc, text = self._run(descriptor, self._bw_home(root),
                                 root / "build", force=True)
            self.assertEqual(rc, 0, text)
            self.assertFalse(sentinel.exists())
            self.assertTrue((target / "DemoToolsDemo" / "Tests").is_dir())
            self.assertTrue((target / "DemoToolsDemo.application").is_dir())

    def test_generate_demo_failure_keeps_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _write_demo_descriptor(root)
            target = root / "build" / "demo-bwapp"
            sentinel = target / "DemoToolsDemo" / "keep.txt"
            sentinel.parent.mkdir(parents=True)
            sentinel.write_text("keep", encoding="utf-8")
            bw_home = self._bw_home(
                root, body=_fake_bwdesign_body(error="[ERROR] boom"))
            rc, text = self._run(descriptor, bw_home, root / "build", force=True)
            self.assertNotEqual(rc, 0)
            self.assertIn("[ERROR] boom", text)
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")
            self.assertEqual(list(target.parent.glob(".demo-bwapp.*")), [])


class CliOptionsTest(unittest.TestCase):
    def test_test_command_accepts_bwdesign_options(self):
        from palettekit.cli import build_parser
        args = build_parser().parse_args([
            "test", "--generate-demo", "--demo-export", "--bwdesign-timeout", "42",
            "--demo-dir", "my-demo", "--force",
        ])
        self.assertTrue(args.generate_demo)
        self.assertTrue(args.demo_export)
        self.assertEqual(args.bwdesign_timeout, 42)
        self.assertEqual(args.demo_dir, "my-demo")
        self.assertTrue(args.force)


class EngineTestIntegrationTest(unittest.TestCase):
    def _write_descriptor(self, root: Path, demo: bool = False) -> Path:
        demo_line = "demo:\n  appDir: bwapp\n" if demo else ""
        path = root / "palette.yaml"
        path.write_text(
            "palette:\n"
            "  name: DemoTools\n"
            "  package: com.acme.bw.demotools\n"
            "  version: 1.0.0\n"
            f"{demo_line}"
            "activities:\n"
            "  - name: PriceOrder\n"
            "    input:\n"
            "      - { name: orderId, type: string }\n",
            encoding="utf-8")
        return path

    def _write_demo_projects(self, root: Path) -> None:
        demo = root / "bwapp"
        module = demo / "PriceOrderDemo"
        application = demo / "PriceOrderDemo.application"
        for project, header in (
            (module, "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n"),
            (application, "TIBCO-BW-Application: META-INF/TIBCO.xml\n"),
        ):
            (project / "META-INF").mkdir(parents=True)
            (project / "META-INF" / "MANIFEST.MF").write_text(
                "Manifest-Version: 1.0\n"
                f"Bundle-SymbolicName: {project.name}\n"
                "Bundle-Version: 1.0.0.qualifier\n" + header)

    def test_missing_demo_dir_falls_back_to_message(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None)
            self.assertEqual(rc, 2)
            self.assertIn("demo.appDir", out.getvalue())

    def test_generate_demo_dry_run_prints_console_commands_without_bw(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None, generate_demo=True, dry_run=True)
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("system:createBWApplicationModule DemoToolsDemo", text)
            self.assertIn("bw.demotools.priceorder", text)
            self.assertIn("system:validate DemoToolsDemo", text)
            self.assertIn("configured in the generated .bwp", text)

    def test_generate_demo_without_bw_fails_clearly(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None, generate_demo=True)
            self.assertEqual(rc, 2)
            self.assertIn("--generate-demo needs a BW installation", out.getvalue())

    def test_existing_demo_without_bw_prints_instructions(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = self._write_descriptor(root, demo=True)
            self._write_demo_projects(root)
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=root / "build",
                                      bw_home=None)
            self.assertEqual(rc, 0)
            self.assertIn("headless engine is not available", out.getvalue())


if __name__ == "__main__":
    unittest.main()
