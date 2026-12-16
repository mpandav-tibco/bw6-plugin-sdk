"""Tests for descriptor inheritance: ``abstract`` activities/shared resources
and single-parent ``extends`` resolution at load time."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import yaml

from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors
from palettekit.plan import format_plan

try:
    import jsonschema  # noqa: F401
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


def _palette():
    return {"name": "InheritTools", "package": "com.acme.bw.inherittools",
            "displayName": "Inherit Tools", "namespace": "http://ns.acme.com/bw/inherittools",
            "version": "1.0.0", "provider": "ACME Corp"}


def _base_activity():
    return {
        "name": "BaseCall", "abstract": True, "kind": "sync",
        "description": "Base description", "schema": "inline",
        "runtimeTemplate": "sync",
        "properties": [
            {"name": "endpoint", "label": "Endpoint", "default": "https://example.com"},
            {"name": "timeout", "label": "Timeout", "type": "int", "default": "30",
             "tab": "advanced"},
        ],
        "input": [
            {"name": "correlationId", "type": "string"},
            {"name": "payload", "type": "string"},
        ],
        "output": [{"name": "result", "type": "string"}],
        "fault": [
            {"name": "errorCode", "type": "string", "optional": True},
            {"name": "errorMsg", "type": "string", "optional": True},
        ],
    }


def _child_activity():
    return {
        "name": "FetchOrder", "extends": "BaseCall",
        "description": "Fetches an order",
        "properties": [
            {"name": "timeout", "label": "Timeout (s)", "type": "int", "default": "60",
             "tab": "advanced"},
            {"name": "retries", "label": "Retries", "type": "int", "default": "3"},
        ],
        "input": [{"name": "orderId", "type": "string"}],
        "output": [{"name": "confirmation", "type": "string", "optional": True}],
        "fault": [{"name": "errorMsg", "type": "string", "default": "ignored"}],
    }


def _load_data(data):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return load(path)


def _data(activities=None, shared=None):
    data = {"palette": _palette(), "activities": activities or [_child_activity()]}
    if shared is not None:
        data["sharedResources"] = shared
    return data


def _base_with_child(child=None, base=None):
    return _data(activities=[base or _base_activity(), child or _child_activity()])


class MergePrecedenceTest(unittest.TestCase):
    def test_properties_merged_by_name_child_overrides_base_order_first(self):
        descriptor = _load_data(_base_with_child())
        self.assertEqual([a.name for a in descriptor.activities], ["FetchOrder"])
        activity = descriptor.activities[0]
        self.assertEqual([p.name for p in activity.properties],
                         ["endpoint", "timeout", "retries"])
        timeout = activity.properties[1]
        self.assertEqual((timeout.label, timeout.default, timeout.tab),
                         ("Timeout (s)", "60", "advanced"))
        self.assertEqual(activity.properties[0].default, "https://example.com")

    def test_input_output_fault_merged_by_name(self):
        activity = _load_data(_base_with_child()).activities[0]
        self.assertEqual([f.name for f in activity.input],
                         ["correlationId", "payload", "orderId"])
        self.assertEqual([f.name for f in activity.output], ["result", "confirmation"])
        self.assertEqual([f.name for f in activity.fault], ["errorCode", "errorMsg"])
        # fault override replaced the base entry in its base position
        self.assertFalse(activity.fault[1].optional)

    def test_scalars_child_overrides_and_unset_inherits(self):
        activity = _load_data(_base_with_child()).activities[0]
        self.assertEqual(activity.description, "Fetches an order")
        self.assertEqual(activity.kind, "sync")          # inherited (and matching)
        self.assertEqual(activity.schema, "inline")        # inherited
        self.assertEqual(activity.runtime_template, "sync")  # inherited
        self.assertEqual(activity.extends, "BaseCall")
        self.assertFalse(activity.abstract)

    def test_resource_and_documentation_inherit(self):
        base = _base_activity()
        base["documentation"] = "Shared docs."
        shared = [{"name": "ApiConnection", "displayName": "API Connection",
                   "fields": [{"name": "host", "type": "string"}]}]
        base["resource"] = "ApiConnection"
        descriptor = _load_data(_data(
            activities=[base, _child_activity()], shared=shared))
        activity = descriptor.activities[0]
        self.assertEqual(activity.resource, "ApiConnection")
        self.assertEqual(activity.documentation, "Shared docs.")

    def test_custom_tabs_merged_and_inherited_tab_usable_by_child(self):
        base = _base_activity()
        base["customTabs"] = [{"name": "Diagnostics", "label": "Diagnostics"}]
        base["properties"].append(
            {"name": "debugLevel", "label": "Debug Level", "default": "INFO",
             "tab": "Diagnostics"})
        child = _child_activity()
        child["customTabs"] = [{"name": "Audit", "label": "Audit"}]
        child["properties"].append(
            {"name": "traceFile", "label": "Trace File", "tab": "Diagnostics"})
        activity = _load_data(_data(activities=[base, child])).activities[0]
        self.assertEqual([t.name for t in activity.custom_tabs], ["Diagnostics", "Audit"])
        self.assertEqual([p.name for p in activity.custom_properties("Diagnostics")],
                         ["debugLevel", "traceFile"])

    def test_resolution_happens_before_property_validation(self):
        # The child's rule and valuesFrom reference properties only the
        # abstract base declares; they are valid after the merge.
        base = _base_activity()
        base["properties"] = [
            {"name": "authMode", "label": "Auth Mode", "enum": ["BASIC", "OAUTH"]},
            {"name": "operations", "label": "Operations", "default": "list,get"},
        ]
        child = _child_activity()
        child["properties"] = [
            {"name": "token", "label": "Token",
             "visibleWhen": {"field": "authMode", "equals": "OAUTH"}},
            {"name": "operation", "label": "Operation",
             "valuesFrom": {"property": "operations"}},
        ]
        activity = _load_data(_data(activities=[base, child])).activities[0]
        props = {p.name: p for p in activity.properties}
        self.assertEqual(props["token"].visible_when.field, "authMode")
        self.assertEqual(props["operation"].values_from.property, "operations")


class ChainAndKindTest(unittest.TestCase):
    def test_chain_a_b_c(self):
        root = {"name": "RootCall", "abstract": True, "kind": "sync",
                "properties": [{"name": "endpoint", "label": "Endpoint", "default": "x"},
                               {"name": "timeout", "label": "Timeout", "default": "10"}],
                "input": [{"name": "rootIn", "type": "string"}],
                "output": [{"name": "result", "type": "string"}]}
        middle = {"name": "MiddleCall", "abstract": True, "extends": "RootCall",
                  "properties": [{"name": "timeout", "label": "Timeout", "default": "20"},
                                 {"name": "retries", "label": "Retries", "default": "1"}],
                  "input": [{"name": "middleIn", "type": "string"}]}
        leaf = {"name": "LeafCall", "extends": "MiddleCall",
                "properties": [{"name": "leafProp", "label": "Leaf", "default": "y"}],
                "output": [{"name": "leafOut", "type": "string"}]}
        descriptor = _load_data(_data(activities=[root, middle, leaf]))
        self.assertEqual([a.name for a in descriptor.activities], ["LeafCall"])
        activity = descriptor.activities[0]
        self.assertEqual([p.name for p in activity.properties],
                         ["endpoint", "timeout", "retries", "leafProp"])
        self.assertEqual(activity.properties[1].default, "20")
        self.assertEqual([f.name for f in activity.input], ["rootIn", "middleIn"])
        self.assertEqual([f.name for f in activity.output], ["result", "leafOut"])
        self.assertEqual(descriptor.activities_from_inheritance, 1)

    def test_concrete_parent_can_be_extended(self):
        base = _base_activity()
        base.pop("abstract")
        descriptor = _load_data(_data(activities=[base, _child_activity()]))
        self.assertEqual([a.name for a in descriptor.activities], ["BaseCall", "FetchOrder"])
        self.assertEqual(descriptor.activities_from_inheritance, 1)

    def test_child_may_omit_kind_and_inherits_it(self):
        base = _base_activity()
        base["kind"] = "async"
        child = _child_activity()
        descriptor = _load_data(_data(activities=[base, child]))
        self.assertEqual(descriptor.activities[0].kind, "async")

    def test_kind_alias_does_not_conflict(self):
        base = _base_activity()
        base["kind"] = "signal-in"
        child = _child_activity()
        child["kind"] = "signalin"
        child.pop("input", None)
        descriptor = _load_data(_data(activities=[base, child]))
        self.assertEqual(descriptor.activities[0].kind, "signalin")

    def test_kind_conflict_is_rejected(self):
        child = _child_activity()
        child["kind"] = "async"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), child]))
        self.assertIn("kind", str(ctx.exception))
        self.assertIn("BaseCall", str(ctx.exception))

    def test_kind_conflict_with_defaulted_parent_kind_is_rejected(self):
        base = _base_activity()
        del base["kind"]  # effective kind is the sync default
        child = _child_activity()
        child["kind"] = "starter"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[base, child]))
        self.assertIn("kind", str(ctx.exception))


class InheritanceErrorTest(unittest.TestCase):
    def test_cycle_is_rejected(self):
        first = {"name": "Alpha", "abstract": True, "extends": "Beta",
                 "output": [{"name": "ok", "type": "string"}]}
        second = {"name": "Beta", "abstract": True, "extends": "Alpha",
                  "output": [{"name": "ok", "type": "string"}]}
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[first, second]))
        self.assertIn("cycle", str(ctx.exception).lower())

    def test_self_extends_is_a_cycle(self):
        only = {"name": "Solo", "extends": "Solo",
                "output": [{"name": "ok", "type": "string"}]}
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[only]))
        self.assertIn("cycle", str(ctx.exception).lower())

    def test_unknown_parent_is_rejected(self):
        child = _child_activity()
        child["extends"] = "MissingBase"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[child]))
        message = str(ctx.exception)
        self.assertIn("unknown", message.lower())
        self.assertIn("MissingBase", message)

    def test_multiple_inheritance_is_rejected(self):
        child = _child_activity()
        child["extends"] = ["BaseCall", "OtherBase"]
        with self.assertRaises(ValueError) as ctx:
            _load_data(_base_with_child(child=child))
        self.assertIn("single", str(ctx.exception))

    def test_activity_extending_shared_resource_is_rejected(self):
        shared = [{"name": "ApiConnection", "displayName": "API",
                   "fields": [{"name": "host", "type": "string"}]}]
        child = _child_activity()
        child["extends"] = "ApiConnection"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[child], shared=shared))
        self.assertIn("shared resource", str(ctx.exception))

    def test_shared_resource_extending_activity_is_rejected(self):
        shared = [{"name": "ApiConnection", "extends": "FetchOrder",
                   "fields": [{"name": "host", "type": "string"}]}]
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), _child_activity()], shared=shared))
        self.assertIn("activity", str(ctx.exception))

    def test_non_boolean_abstract_is_rejected(self):
        base = _base_activity()
        base["abstract"] = "true"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_base_with_child(base=base))
        self.assertIn("abstract", str(ctx.exception))

    def test_empty_extends_is_rejected(self):
        child = _child_activity()
        child["extends"] = ""
        with self.assertRaises(ValueError) as ctx:
            _load_data(_base_with_child(child=child))
        self.assertIn("extends", str(ctx.exception))

    def test_only_abstract_activities_is_an_error(self):
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity()]))
        self.assertIn("non-abstract", str(ctx.exception))

    def test_unused_abstract_is_ok_and_not_generated(self):
        standalone = {"name": "Standalone",
                      "output": [{"name": "ok", "type": "string"}]}
        descriptor = _load_data(_data(activities=[_base_activity(), standalone]))
        self.assertEqual([a.name for a in descriptor.activities], ["Standalone"])
        self.assertEqual(descriptor.activities_from_inheritance, 0)

    def test_duplicate_concrete_names_after_expansion_are_rejected(self):
        other = _child_activity()
        other["description"] = "Another activity with the same name"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), _child_activity(), other]))
        self.assertIn("activity names must be unique", str(ctx.exception))

    def test_generated_class_names_stay_unique_after_expansion(self):
        second = _child_activity()
        second["name"] = "SubmitOrder"
        descriptor = _load_data(_data(activities=[_base_activity(), _child_activity(), second]))
        class_names = [f"{a.name}{suffix}" for a in descriptor.activities
                       for suffix in ("Input", "Output", "Fault", "ActivityBase")]
        self.assertEqual(len(class_names), len(set(class_names)))


class SharedResourceInheritanceTest(unittest.TestCase):
    def _shared(self):
        return [
            {"name": "BaseConnection", "abstract": True,
             "displayName": "Base Connection",
             "customSections": [{"name": "Diagnostics", "label": "Diagnostics"}],
             "fields": [
                 {"name": "host", "type": "string", "default": "localhost"},
                 {"name": "port", "type": "int", "default": "8080"},
                 {"name": "authMode", "type": "string", "enum": ["BASIC", "OAUTH"]},
             ]},
            {"name": "ApiConnection", "extends": "BaseConnection",
             "fields": [
                 {"name": "port", "type": "int", "default": "8443"},
                 {"name": "apiKey", "type": "password", "optional": True},
                 {"name": "token", "type": "password", "optional": True,
                  "visibleWhen": {"field": "authMode", "equals": "OAUTH"}},
             ]},
        ]

    def test_shared_resource_fields_merged_and_abstract_filtered(self):
        descriptor = _load_data(_data(
            activities=[_base_activity(), _child_activity()], shared=self._shared()))
        self.assertEqual([s.name for s in descriptor.shared_resources], ["ApiConnection"])
        resource = descriptor.shared_resources[0]
        self.assertEqual(resource.display_name, "Base Connection")  # inherited scalar
        self.assertEqual([f.name for f in resource.fields],
                         ["host", "port", "authMode", "apiKey", "token"])
        self.assertEqual(resource.fields[1].default, "8443")  # child override, base position
        self.assertEqual([s.name for s in resource.custom_sections], ["Diagnostics"])
        self.assertEqual(resource.extends, "BaseConnection")
        self.assertEqual(descriptor.shared_resources_from_inheritance, 1)

    def test_activity_may_bind_concrete_child_of_abstract_resource(self):
        child = _child_activity()
        child["resource"] = "ApiConnection"
        descriptor = _load_data(_data(activities=[_base_activity(), child],
                                       shared=self._shared()))
        self.assertEqual(descriptor.activities[0].resource, "ApiConnection")

    def test_binding_to_abstract_shared_resource_is_rejected(self):
        child = _child_activity()
        child["resource"] = "BaseConnection"
        shared = self._shared()
        shared.append({"name": "ApiConnection2", "extends": "BaseConnection", "fields": []})
        # BaseConnection stays abstract in this descriptor.
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), child], shared=shared))
        self.assertIn("abstract", str(ctx.exception))

    def test_shared_resource_unknown_parent_is_rejected(self):
        shared = self._shared()
        shared[1]["extends"] = "MissingConnection"
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), _child_activity()], shared=shared))
        self.assertIn("MissingConnection", str(ctx.exception))

    def test_shared_resource_cycle_is_rejected(self):
        shared = [
            {"name": "First", "abstract": True, "extends": "Second", "fields": []},
            {"name": "Second", "abstract": True, "extends": "First", "fields": []},
        ]
        with self.assertRaises(ValueError) as ctx:
            _load_data(_data(activities=[_base_activity(), _child_activity()], shared=shared))
        self.assertIn("cycle", str(ctx.exception).lower())


class MultiFileRefTest(unittest.TestCase):
    def test_parent_activity_and_resource_via_ref(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "base.yaml").write_text(yaml.safe_dump(_base_activity(), sort_keys=False))
            (root / "conn.yaml").write_text(
                "name: BaseConnection\nabstract: true\ndisplayName: Base Connection\n"
                "fields:\n  - {name: host, type: string, default: localhost}\n")
            child = _child_activity()
            child["resource"] = "ApiConnection"
            data = {"palette": _palette(),
                    "sharedResources": [
                        {"ref": "./conn.yaml"},
                        {"name": "ApiConnection", "extends": "BaseConnection",
                         "fields": [{"name": "apiKey", "type": "password",
                                     "optional": True}]},
                    ],
                    "activities": [{"ref": "./base.yaml"}, child]}
            path = root / "palette.yaml"
            path.write_text(yaml.safe_dump(data, sort_keys=False))
            descriptor = load(path)
            self.assertEqual([a.name for a in descriptor.activities], ["FetchOrder"])
            self.assertEqual([p.name for p in descriptor.activities[0].properties][:2],
                             ["endpoint", "timeout"])
            self.assertEqual([s.name for s in descriptor.shared_resources], ["ApiConnection"])
            self.assertEqual([f.name for f in descriptor.shared_resources[0].fields],
                             ["host", "apiKey"])

    def test_child_activity_via_ref_extends_inline_parent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "child.yaml").write_text(yaml.safe_dump(_child_activity(), sort_keys=False))
            data = {"palette": _palette(),
                    "activities": [_base_activity(), {"ref": "./child.yaml"}]}
            path = root / "palette.yaml"
            path.write_text(yaml.safe_dump(data, sort_keys=False))
            descriptor = load(path)
            self.assertEqual([a.name for a in descriptor.activities], ["FetchOrder"])


class SchemaTest(unittest.TestCase):
    def test_schema_defines_abstract_and_extends(self):
        schema = descriptor_schema()
        for section in ("activity", "sharedResource"):
            props = schema["$defs"][section]["properties"]
            abstract = props["abstract"]
            self.assertEqual(
                {k: v for k, v in abstract.items() if k != "description"}, {"type": "boolean"})
            self.assertTrue(abstract.get("description", "").strip())
            self.assertEqual(props["extends"]["type"], "string")

    @unittest.skipIf(not HAS_JSONSCHEMA, "jsonschema not installed")
    def test_semantic_errors_reject_bad_abstract_and_extends(self):
        good = _data(activities=[_base_activity(), _child_activity()])
        self.assertEqual(semantic_errors(good), [])
        bad = _data(activities=[_base_activity(), _child_activity()])
        bad["activities"][0]["abstract"] = "yes"
        self.assertTrue(any("abstract" in e for e in semantic_errors(bad)))
        bad = _data(activities=[_base_activity(), _child_activity()])
        bad["activities"][1]["extends"] = 42
        self.assertTrue(any("extends" in e for e in semantic_errors(bad)))


class GeneratePlanDocsTest(unittest.TestCase):
    def test_abstract_entries_are_not_generated(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shared = [{"name": "BaseConnection", "abstract": True, "fields": [
                          {"name": "host", "type": "string"}]},
                      {"name": "ApiConnection", "extends": "BaseConnection", "fields": [
                          {"name": "apiKey", "type": "password", "optional": True}]}]
            path = root / "palette.yaml"
            path.write_text(yaml.safe_dump(
                _data(activities=[_base_activity(), _child_activity()], shared=shared),
                sort_keys=False))
            out = root / "out"
            self.assertEqual(cli_main(["generate", "-d", str(path), "-o", str(out)]), 0)
            generated = [p.relative_to(out / "workspace").as_posix()
                         for p in (out / "workspace").rglob("*") if p.is_file()]
            self.assertTrue(any("FetchOrder" in rel for rel in generated))
            self.assertFalse(any("BaseCall" in rel or "BaseConnection" in rel
                                 for rel in generated), generated)
            self.assertFalse((root / "logic" / "BaseCallSynchronousActivity.java").exists())

    def test_plan_lists_only_concrete_activities_with_extends(self):
        descriptor = _load_data(_base_with_child())
        plan = format_plan(descriptor)
        self.assertIn("Activities (1)", plan)
        self.assertIn("FetchOrder", plan)
        self.assertIn("extends=BaseCall", plan)
        self.assertNotIn("BaseCall:", plan)

    def test_docs_cover_concrete_entries_with_inherited_fields(self):
        from palettekit.docgen import generate_docs

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "palette.yaml"
            path.write_text(yaml.safe_dump(_base_with_child(), sort_keys=False))
            written = generate_docs(load(path), root / "doc")
            text = "\n".join(p.read_text(encoding="utf-8") for p in written)
            self.assertIn("FetchOrder", text)
            self.assertIn("errorCode", text)  # inherited fault field is documented
            self.assertIn("extends", text.lower())
            self.assertNotIn("<h1>BaseCall</h1>", text)

    def test_validate_reports_inheritance_counts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shared = [{"name": "BaseConnection", "abstract": True, "fields": []},
                      {"name": "ApiConnection", "extends": "BaseConnection", "fields": []}]
            path = root / "palette.yaml"
            path.write_text(yaml.safe_dump(
                _data(activities=[_base_activity(), _child_activity()], shared=shared),
                sort_keys=False))
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli_main(["validate", "-d", str(path)])
            self.assertEqual(code, 0)
            self.assertIn("1 activities, 1 shared resources from inheritance", buf.getvalue())
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli_main(["validate", "-d", str(path), "--json"])
            self.assertEqual(code, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["activitiesFromInheritance"], 1)
            self.assertEqual(data["sharedResourcesFromInheritance"], 1)
            self.assertEqual(data["activities"], ["FetchOrder"])


class DesignerRoundTripTest(unittest.TestCase):
    TEXT = """\
palette:
  name: InheritTools
  displayName: Inherit Tools
  package: com.acme.bw.inherittools
  namespace: http://ns.acme.com/bw/inherittools
  version: 1.0.0
  provider: ACME Corp
sharedResources:
  - name: BaseConnection
    abstract: true
    displayName: Base Connection
    fields:
      - {name: host, type: string, default: localhost}
  - name: ApiConnection
    extends: BaseConnection
    fields:
      - {name: apiKey, type: password}
activities:
  # shared base activity (template only)
  - name: BaseCall
    abstract: true
    kind: sync
    properties:
      - {name: timeout, label: Timeout, type: int, default: "30"}
    fault:
      - {name: errorCode, type: string}
  - name: FetchOrder
    extends: BaseCall
    description: Fetches an order
    output:
      - {name: result, type: string}
"""

    def test_save_does_not_flatten_inheritance(self):
        from palettekit.ui import server as ui_server

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "palette.yaml"
            root.write_text(self.TEXT, encoding="utf-8")
            state = ui_server.descriptor_state(root)
            self.assertTrue(state["ok"], state.get("error"))
            model = state["model"]
            model["palette"]["version"] = "2.0.0"
            model["activities"][1]["description"] = "Fetches an order, quickly"
            text = ui_server._render_model(root, model)
            self.assertIn("abstract: true", text)
            self.assertIn("extends: BaseCall", text)
            self.assertIn("extends: BaseConnection", text)
            self.assertIn("2.0.0", text)
            # Inherited entries stay in the base only; the child is not flattened.
            self.assertEqual(text.count("name: timeout"), 1)
            self.assertEqual(text.count("name: errorCode"), 1)

    def test_preview_flags_abstract_and_extends(self):
        from palettekit.ui.server import preview_structure

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "palette.yaml"
            root.write_text(self.TEXT, encoding="utf-8")
            model = yaml.safe_load(self.TEXT)
            preview = preview_structure(model)
            self.assertTrue(preview["activities"][0]["abstract"])
            self.assertEqual(preview["activities"][1]["extends"], "BaseCall")
            self.assertTrue(preview["sharedResources"][0]["abstract"])
            self.assertEqual(preview["sharedResources"][1]["extends"], "BaseConnection")


if __name__ == "__main__":
    unittest.main()
