"""Import activity input/output/fault schemas from XSD / WSDL files."""

import json
import shutil
import tempfile
import textwrap
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

import yaml

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors, unknown_keys
from palettekit.schema import generate_activity_xsd
from palettekit.ui.server import make_handler, preview_structure
from tests.bwenv import bw_home

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "schemas"
BW_HOME = bw_home()


def descriptor_text(body: str) -> str:
    indented = textwrap.indent(textwrap.dedent(body).strip("\n"), "    ")
    return (
        "palette:\n"
        "  name: Imports\n"
        "  displayName: Imports\n"
        "  package: com.example.imports\n"
        "  namespace: http://example.com/palette/imports\n"
        "  version: 1.0.0\n"
        "  provider: Example\n"
        "activities:\n"
        "  - name: GetOrder\n"
        "    kind: sync\n"
        f"{indented}\n"
    )


def write_project(root: Path, body: str) -> Path:
    shutil.copytree(FIXTURES, root / "schemas", dirs_exist_ok=True)
    path = root / "palette.yaml"
    path.write_text(descriptor_text(body), encoding="utf-8")
    return path


def load_activity(body: str):
    with tempfile.TemporaryDirectory() as td:
        return load(write_project(Path(td), body)).activity


def names(fields) -> list[str]:
    return [f.name for f in fields]


def by_name(fields) -> dict:
    return {f.name: f for f in fields}


def input_of(body: str):
    return load_activity(body).input


class SchemaImportXsdTest(unittest.TestCase):
    def test_flat_sequence_maps_scalar_types_and_optional(self):
        fields = input_of("inputSchema: {file: schemas/flat.xsd, element: FlatRequest}")
        self.assertEqual(names(fields), [
            "orderId", "count", "quantity", "total", "big", "small", "active", "ratio",
            "score", "day", "at", "clock", "link", "payload", "nickname"])
        types = {f.name: f.type for f in fields}
        self.assertEqual(types, {
            "orderId": "string", "count": "int", "quantity": "int", "total": "decimal",
            "big": "long", "small": "short", "active": "boolean", "ratio": "double",
            "score": "float", "day": "date", "at": "datetime", "clock": "time",
            "link": "anyuri", "payload": "string", "nickname": "string"})
        self.assertTrue(by_name(fields)["nickname"].optional)
        self.assertFalse(by_name(fields)["orderId"].optional)

    def test_nested_named_and_anonymous_complex_types(self):
        fields = input_of("inputSchema: {file: schemas/nested.xsd, element: NestedRequest}")
        got = by_name(fields)
        self.assertEqual(names(fields), ["customer", "billingAddress", "note"])
        self.assertEqual(got["customer"].type, "object")
        self.assertEqual(names(got["customer"].fields), ["name", "address", "previousAddress"])
        address = by_name(got["customer"].fields)["address"]
        self.assertEqual(names(address.fields), ["street", "zip"])
        self.assertTrue(by_name(address.fields)["zip"].optional)
        self.assertTrue(got["customer"].fields[2].optional)
        self.assertEqual(names(got["billingAddress"].fields), ["street", "country"])

    def test_orders_include_enum_and_wrapper_array(self):
        fields = input_of("inputSchema: {file: schemas/orders.xsd, element: OrderRequest}")
        got = by_name(fields)
        self.assertEqual(names(fields),
                         ["orderId", "customer", "items", "priority", "discountCode"])
        customer = by_name(got["customer"].fields)
        self.assertEqual(customer["segment"].enum, ["GOLD", "SILVER", "BRONZE"])
        self.assertEqual(names(customer["address"].fields), ["street", "city", "zip"])
        self.assertEqual(got["priority"].type, "string")
        self.assertEqual(got["priority"].enum, ["LOW", "NORMAL", "HIGH"])
        items = got["items"]
        self.assertEqual(items.type, "object")
        self.assertEqual(names(items.fields[0].fields), ["sku", "quantity", "unitPrice"])
        self.assertEqual(items.fields[0].type, "array")
        self.assertEqual(items.fields[0].item_name, "item")
        self.assertTrue(got["discountCode"].optional)

    def test_arrays_scalar_bounded_and_complex(self):
        fields = input_of("inputSchema: {file: schemas/arrays.xsd, element: ArrayRequest}")
        got = by_name(fields)
        self.assertEqual(names(fields), ["tags", "scores", "line", "addresses"])
        self.assertEqual((got["tags"].type, got["tags"].item_type), ("array", "string"))
        self.assertEqual(got["tags"].item_name, "tags")
        self.assertFalse(got["tags"].optional)
        self.assertEqual((got["scores"].type, got["scores"].item_type), ("array", "int"))
        self.assertTrue(got["scores"].optional)
        self.assertEqual(got["line"].type, "array")
        self.assertEqual(names(got["line"].fields), ["sku", "quantity"])
        addresses = by_name(got["addresses"].fields)["address"]
        self.assertEqual(addresses.type, "array")
        self.assertEqual(names(addresses.fields), ["street"])

    def test_anonymous_root_type(self):
        fields = input_of("inputSchema: {file: schemas/anonymous.xsd, element: AnonRequest}")
        got = by_name(fields)
        self.assertEqual(names(fields), ["name", "detail"])
        self.assertEqual(got["detail"].type, "object")
        self.assertEqual(names(got["detail"].fields), ["code", "flag"])
        self.assertTrue(got["detail"].fields[1].optional)

    def test_all_compositor(self):
        fields = input_of("inputSchema: {file: schemas/all.xsd, element: AllRequest}")
        self.assertEqual(names(fields), ["alpha", "beta"])
        self.assertTrue(fields[1].optional)

    def test_xs_import_of_local_file(self):
        fields = input_of("inputSchema: {file: schemas/import-main.xsd, element: ImportRequest}")
        price = by_name(fields)["price"]
        self.assertEqual(price.type, "object")
        self.assertEqual(names(price.fields), ["amount", "currency"])
        self.assertEqual(price.fields[0].type, "decimal")

    def test_output_and_fault_schemas(self):
        activity = load_activity(textwrap.dedent("""\
            inputSchema: {file: schemas/orders.xsd, element: OrderRequest}
            outputSchema: {file: schemas/orders.xsd, element: OrderResponse}
            faultSchema: {file: schemas/orders.xsd, element: OrderFault}"""))
        self.assertEqual(names(activity.output), ["orderId", "total", "currency"])
        self.assertEqual(names(activity.fault), ["errorCode", "errorMsg"])
        self.assertTrue(all(f.optional for f in activity.fault))

    def test_paths_are_relative_to_descriptor_not_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "proj"
            root.mkdir()
            descriptor = load(write_project(
                root, "inputSchema: {file: schemas/flat.xsd, element: FlatRequest}"))
            self.assertEqual(descriptor.activity.input[0].name, "orderId")


class SchemaImportWsdlTest(unittest.TestCase):
    def test_message_selects_single_element_part(self):
        fields = input_of("inputSchema: {file: schemas/service.wsdl, message: GetOrder}")
        self.assertEqual(names(fields), ["orderId", "includeDetails"])
        self.assertTrue(fields[1].optional)

    def test_element_selects_directly(self):
        activity = load_activity(
            "outputSchema: {file: schemas/service.wsdl, element: GetOrderResponse}")
        self.assertEqual(names(activity.output), ["orderId", "total"])

    def test_fault_message(self):
        activity = load_activity(
            "faultSchema: {file: schemas/service.wsdl, message: GetOrderFaultMessage}")
        self.assertEqual(names(activity.fault), ["errorCode", "errorMsg"])

    def test_type_typed_and_multi_part_messages_are_rejected(self):
        for message in ("RawOrder", "MultiPart", "NoSuchMessage"):
            with self.subTest(message=message):
                with self.assertRaises(ValueError) as caught:
                    input_of(
                        f"inputSchema: {{file: schemas/service.wsdl, message: {message}}}")
                self.assertIn("service.wsdl", str(caught.exception))


class SchemaImportValidationTest(unittest.TestCase):
    def test_inline_and_schema_keys_are_mutually_exclusive(self):
        cases = [
            ("input", "inputSchema:\n  file: schemas/flat.xsd\n  element: FlatRequest"),
            ("output", "outputSchema:\n  file: schemas/flat.xsd\n  element: FlatRequest"),
            ("fault", "faultSchema:\n  file: schemas/flat.xsd\n  element: FlatRequest"),
        ]
        for key, schema_key in cases:
            with self.subTest(key=key):
                body = f"{key}:\n  - {{name: x, type: string}}\n{schema_key}"
                with self.assertRaises(ValueError) as caught:
                    load_activity(body)
                message = str(caught.exception)
                self.assertIn(key, message)
                self.assertIn(f"{key}Schema", message)
                self.assertIn("mutually exclusive", message)

    def test_invalid_schema_specs(self):
        bad = [
            "inputSchema: schemas/flat.xsd",
            "inputSchema: {element: FlatRequest}",
            "inputSchema: {file: '', element: FlatRequest}",
            "inputSchema: {file: schemas/flat.xsd}",
            "inputSchema: {file: schemas/flat.xsd, element: ''}",
            "inputSchema: {file: schemas/flat.xsd, element: FlatRequest, message: GetOrder}",
            "inputSchema: {file: schemas/flat.xsd, element: FlatRequest, bogus: true}",
            "inputSchema: {file: 3, element: FlatRequest}",
        ]
        for body in bad:
            with self.subTest(body=body), self.assertRaises(ValueError):
                load_activity(body)

    def test_missing_file_element_and_message_selector_on_xsd(self):
        cases = [
            "inputSchema: {file: schemas/nope.xsd, element: FlatRequest}",
            "inputSchema: {file: schemas/flat.xsd, element: Nope}",
            "inputSchema: {file: schemas/flat.xsd, message: GetOrder}",
        ]
        for body in cases:
            with self.subTest(body=body):
                with self.assertRaises(ValueError) as caught:
                    load_activity(body)
                self.assertIn("schemas", str(caught.exception))

    def test_missing_include_and_malformed_xml(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "schemas").mkdir()
            (root / "schemas" / "main.xsd").write_text(textwrap.dedent("""\
                <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
                           targetNamespace="http://example.com/x">
                  <xs:include schemaLocation="gone.xsd"/>
                  <xs:element name="R"><xs:complexType><xs:sequence>
                    <xs:element name="a" type="xs:string"/>
                  </xs:sequence></xs:complexType></xs:element>
                </xs:schema>
                """), encoding="utf-8")
            (root / "schemas" / "broken.xsd").write_text("<xs:schema", encoding="utf-8")
            for fname in ("main.xsd", "broken.xsd"):
                with self.subTest(file=fname):
                    path = root / "palette.yaml"
                    path.write_text(descriptor_text(
                        f"inputSchema: {{file: schemas/{fname}, element: R}}"),
                        encoding="utf-8")
                    with self.assertRaises(ValueError) as caught:
                        load(path)
                    self.assertIn(fname, str(caught.exception))

    def test_invalid_element_names_behave_like_inline_fields(self):
        with self.assertRaises(ValueError) as caught:
            input_of("inputSchema: {file: schemas/hyphen-name.xsd, element: BadRequest}")
        message = str(caught.exception)
        self.assertIn("hyphen-name.xsd", message)
        self.assertIn("order-id", message)


class SchemaImportUnsupportedTest(unittest.TestCase):
    def test_unsupported_constructs_raise_with_file_and_construct(self):
        cases = {
            "attrs.xsd": "attribute",
            "choice.xsd": "choice",
            "any.xsd": "xs:any",
            "any-attr.xsd": "anyAttribute",
            "attr-group.xsd": "attribute",
            "substitution.xsd": "substitutionGroup",
            "mixed.xsd": "mixed",
            "recursive.xsd": "recursive",
            "extension.xsd": "complexContent",
            "group.xsd": "group",
            "scalar-root.xsd": "complex",
            "unknown-type.xsd": "Missing",
            "enum-int.xsd": "enumeration",
        }
        for fname, needle in cases.items():
            with self.subTest(file=fname):
                with self.assertRaises(ValueError) as caught:
                    input_of(f"inputSchema: {{file: schemas/{fname}, element: BadRequest}}")
                message = str(caught.exception)
                self.assertIn(fname, message)
                self.assertIn(needle, message)


class SchemaImportGenerationTest(unittest.TestCase):
    def test_generated_xsd_uses_imported_fields(self):
        activity = load_activity(textwrap.dedent("""\
            inputSchema: {file: schemas/orders.xsd, element: OrderRequest}
            outputSchema: {file: schemas/orders.xsd, element: OrderResponse}
            faultSchema: {file: schemas/orders.xsd, element: OrderFault}"""))
        xsd = generate_activity_xsd(
            activity.name, "http://example.com/palette/imports",
            activity.input, activity.output, activity.fault)
        self.assertIn('name="orderId"', xsd)
        self.assertIn('name="customer"', xsd)
        self.assertIn('value="GOLD"', xsd)
        self.assertIn('name="total"', xsd)
        self.assertIn('name="errorCode"', xsd)


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class SchemaImportCompileTest(unittest.TestCase):
    def test_generated_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = write_project(root, textwrap.dedent("""\
                inputSchema: {file: schemas/orders.xsd, element: OrderRequest}
                outputSchema: {file: schemas/orders.xsd, element: OrderResponse}
                faultSchema: {file: schemas/orders.xsd, element: OrderFault}"""))
            descriptor = load(path)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


class SchemaImportSchemaTest(unittest.TestCase):
    def test_json_schema_lists_schema_refs(self):
        schema = descriptor_schema()
        activity = schema["$defs"]["activity"]["properties"]
        for key in ("inputSchema", "outputSchema", "faultSchema"):
            prop = activity[key]
            self.assertEqual(
                {k: v for k, v in prop.items() if k != "description"},
                {"$ref": "#/$defs/schemaRef"}, key)
            self.assertTrue(prop.get("description", "").strip(), key)
        ref = schema["$defs"]["schemaRef"]["properties"]
        self.assertEqual(sorted(ref), ["element", "file", "message"])
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A", "inputSchema": {
                    "file": "schemas/a.xsd", "element": "R"}}]}
        self.assertEqual(unknown_keys(data), [])

    def test_semantic_schema_enforces_exactly_one_selector(self):
        def errors(ref):
            data = {"palette": {"name": "X", "package": "com.a.x"},
                    "activities": [{"name": "A", "inputSchema": ref}]}
            return semantic_errors(data)

        self.assertEqual(errors({"file": "schemas/a.xsd", "element": "R"}), [])
        self.assertEqual(errors({"file": "schemas/a.wsdl", "message": "M"}), [])
        for ref in ({"file": "schemas/a.xsd"},
                    {"file": "schemas/a.xsd", "element": "R", "message": "M"},
                    {"element": "R"},
                    {"file": "schemas/a.xsd", "element": "R", "bogus": 1}):
            with self.subTest(ref=ref):
                self.assertTrue(errors(ref), ref)


class SchemaImportUiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.desc = write_project(self.root, textwrap.dedent("""\
            inputSchema:
              file: schemas/orders.xsd
              element: OrderRequest"""))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.desc))
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def request(self, method, path, body=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = json.dumps(body) if body is not None else None
        conn.request(method, path, payload,
                     {"Content-Type": "application/json"} if payload else {})
        res = conn.getresponse()
        data = json.loads(res.read() or b"{}")
        conn.close()
        return res.status, data

    def test_state_validates_schema_import_relative_to_descriptor(self):
        status, state = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertTrue(state["ok"], state.get("error"))

    def test_render_and_save_keep_schema_key_without_inlining(self):
        _, state = self.request("GET", "/api/state")
        model = state["model"]
        model["palette"]["version"] = "2.0.0"
        status, out = self.request("POST", "/api/render", {"model": model})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        self.assertIn("inputSchema:", out["yaml"])
        self.assertIn("schemas/orders.xsd", out["yaml"])
        self.assertIn("element: OrderRequest", out["yaml"])
        self.assertNotIn("name: orderId", out["yaml"])
        status, saved = self.request("POST", "/api/save", {"yaml": out["yaml"]})
        self.assertEqual(status, 200, saved)
        text = self.desc.read_text(encoding="utf-8")
        self.assertIn("inputSchema:", text)
        self.assertNotIn("name: orderId", text)

    def test_preview_structure_carries_schema_ref(self):
        model = yaml.safe_load(self.desc.read_text(encoding="utf-8"))
        preview = preview_structure(model)
        ref = preview["activities"][0]["inputSchema"]
        self.assertEqual(ref, {"file": "schemas/orders.xsd", "element": "OrderRequest"})
        self.assertEqual(preview["activities"][0]["input"], [])


if __name__ == "__main__":
    unittest.main()
