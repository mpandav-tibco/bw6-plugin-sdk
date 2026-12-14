import json
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from palettekit.ui.server import STARTER, dump_model, make_handler, preview_structure, validate_text

try:
    import ruamel.yaml  # noqa: F401
    HAS_RUAMEL = True
except ImportError:
    HAS_RUAMEL = False


class UiModelTest(unittest.TestCase):
    def test_starter_descriptor_is_valid(self):
        ok, error = validate_text(dump_model(STARTER))
        self.assertTrue(ok, error)

    def test_preview_groups_sections_and_skips_hidden(self):
        model = {
            "palette": {"name": "P", "displayName": "Pretty"},
            "sharedResources": [{
                "name": "Client", "displayName": "Client",
                "fields": [
                    {"name": "a", "type": "string", "section": "Connection"},
                    {"name": "b", "type": "boolean", "section": "Connection"},
                    {"name": "c", "type": "string", "section": "Auth", "hidden": True},
                ],
            }],
            "activities": [{
                "name": "Query", "kind": "sync",
                "input": [{"name": "q"}], "output": [{"name": "r"}],
            }],
        }
        preview = preview_structure(model)
        self.assertEqual(preview["palette"], "Pretty")
        sections = preview["sharedResources"][0]["sections"]
        self.assertEqual([s["name"] for s in sections], ["Connection"])
        self.assertEqual([f["name"] for f in sections[0]["fields"]], ["a", "b"])
        self.assertEqual(sections[0]["fields"][1]["control"], "checkbox")
        self.assertEqual([f["name"] for f in preview["activities"][0]["input"]], ["q"])

    def test_invalid_yaml_is_rejected(self):
        ok, error = validate_text("palette: [")
        self.assertFalse(ok)
        self.assertIn("YAML error", error)


COMMENTED_DESCRIPTOR = """\
palette:
  name: Commented
  displayName: Commented
  package: com.example.commented
  namespace: http://ns.example.com/commented
  version: 1.0.0
  provider: Example
sharedResources:
  - name: Client
    displayName: Client
    fields:
      # endpoint of the service
      - name: url
        type: string
        label: Endpoint
        section: Connection
      # how long to wait
      - name: timeout
        type: int
        label: Timeout
        section: Connection
activities:
  - name: Query
    kind: sync
    input:
      - name: q
        type: string
"""


class UiServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.desc = Path(self.tmp.name) / "palette.yaml"
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.desc))
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = json.dumps(body) if body is not None else None
        hdrs = {"Content-Type": "application/json"} if payload else {}
        hdrs.update(headers or {})
        conn.request(method, path, payload, hdrs)
        res = conn.getresponse()
        data = json.loads(res.read() or b"{}")
        conn.close()
        return res.status, data

    def load_commented(self, text=COMMENTED_DESCRIPTOR):
        self.desc.write_text(text, encoding="utf-8")
        status, state = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertTrue(state["ok"], state.get("error"))
        return state["model"]

    def render(self, model):
        status, out = self.request("POST", "/api/render", {"model": model})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        return out["yaml"]

    @unittest.skipUnless(HAS_RUAMEL, "ruamel.yaml is not installed")
    def test_form_edit_keeps_comment_above_field(self):
        model = self.load_commented()
        model["sharedResources"][0]["fields"][0]["label"] = "Service URL"
        text = self.render(model)
        self.assertIn("# endpoint of the service", text)
        self.assertIn("label: Service URL", text)

    @unittest.skipUnless(HAS_RUAMEL, "ruamel.yaml is not installed")
    def test_form_edit_keeps_comment_when_adding_sibling(self):
        model = self.load_commented()
        model["sharedResources"][0]["fields"].append(
            {"name": "retries", "type": "int", "label": "Retries", "section": "Connection"})
        text = self.render(model)
        self.assertIn("# endpoint of the service", text)
        self.assertIn("# how long to wait", text)
        self.assertIn("name: retries", text)

    @unittest.skipUnless(HAS_RUAMEL, "ruamel.yaml is not installed")
    def test_form_edit_drops_comment_with_removed_node(self):
        model = self.load_commented()
        del model["sharedResources"][0]["fields"][0]
        text = self.render(model)
        self.assertNotIn("# endpoint of the service", text)
        self.assertIn("# how long to wait", text)

    def test_unchanged_model_round_trips_original_text(self):
        model = self.load_commented()
        self.assertEqual(self.render(model), COMMENTED_DESCRIPTOR)

    def test_render_falls_back_to_pyyaml_without_ruamel(self):
        self.desc.write_text(COMMENTED_DESCRIPTOR, encoding="utf-8")
        with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
            status, state = self.request("GET", "/api/state")
            self.assertEqual(status, 200)
            self.assertTrue(state["ok"], state.get("error"))
            model = state["model"]
            model["palette"]["version"] = "2.0.0"
            text = self.render(model)
        self.assertIn("2.0.0", text)
        ok, error = validate_text(text)
        self.assertTrue(ok, error)

    def test_state_returns_starter_when_file_missing(self):
        status, data = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertFalse(self.desc.exists())
        self.assertTrue(data["ok"], data.get("error"))
        self.assertEqual(data["model"]["palette"]["name"], "MyTools")

    def test_save_rejects_invalid_descriptor(self):
        status, data = self.request("POST", "/api/save", {"yaml": "palette: {}\n"})
        self.assertEqual(status, 422)
        self.assertFalse(data["ok"])
        self.assertFalse(self.desc.exists())

    def test_save_writes_valid_descriptor(self):
        status, data = self.request("POST", "/api/save", {"yaml": dump_model(STARTER)})
        self.assertEqual(status, 200, data)
        self.assertTrue(self.desc.exists())
        self.assertIn("MyTools", self.desc.read_text())

    def test_parse_then_render_round_trip(self):
        status, data = self.request("POST", "/api/parse", {"yaml": dump_model(STARTER)})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"], data.get("error"))
        model = data["model"]
        model["palette"]["version"] = "2.0.0"
        status, out = self.request("POST", "/api/render", {"model": model})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        self.assertIn("2.0.0", out["yaml"])

    def test_static_index_served(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/")
        res = conn.getresponse()
        body = res.read().decode()
        conn.close()
        self.assertEqual(res.status, 200)
        self.assertIn("PaletteKit Designer", body)
        self.assertIn('data-run="test"', body)

    def test_vendor_asset_served_and_traversal_blocked(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/vendor/codemirror.min.js")
        res = conn.getresponse()
        res.read()
        self.assertEqual(res.status, 200)
        conn.request("GET", "/../server.py")
        res = conn.getresponse()
        res.read()
        self.assertEqual(res.status, 404)
        conn.close()

    def test_cross_origin_post_is_rejected(self):
        status, out = self.request("POST", "/api/validate", {"yaml": dump_model(STARTER)},
                                   headers={"Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertFalse(out["ok"])
        status, out = self.request("POST", "/api/validate", {"yaml": dump_model(STARTER)},
                                   headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))

    def test_project_files_listing_and_read(self):
        self.desc.write_text(dump_model(STARTER), encoding="utf-8")
        (self.desc.parent / "notes.md").write_text("# notes\n", encoding="utf-8")
        status, out = self.request("GET", "/api/files")
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"])
        paths = [f["path"] for f in out["files"]]
        self.assertIn("palette.yaml", paths)
        self.assertIn("notes.md", paths)
        status, file = self.request("GET", "/api/file?path=" + quote("notes.md"))
        self.assertTrue(file["ok"], file.get("error"))
        self.assertEqual(file["content"], "# notes\n")
        status, blocked = self.request("GET", "/api/file?path=../palette.yaml")
        self.assertFalse(blocked["ok"])

    def test_project_file_write(self):
        status, out = self.request("POST", "/api/file", {"path": "docs/design.md", "content": "hello"})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        self.assertEqual((self.desc.parent / "docs" / "design.md").read_text(encoding="utf-8"), "hello")
        status, bad = self.request("POST", "/api/file", {"path": "../escape-ui-test.md", "content": "x"})
        self.assertEqual(status, 422)
        self.assertFalse((self.desc.parent.parent / "escape-ui-test.md").exists())

    def test_plan_endpoint(self):
        status, out = self.request("POST", "/api/plan", {"model": STARTER})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        self.assertIn("My Tools", out["plan"])

    def test_templates_and_reference(self):
        status, out = self.request("GET", "/api/templates")
        self.assertTrue(out["ok"])
        self.assertTrue(any(t["name"] == "starter" for t in out["templates"]))
        status, ref = self.request("GET", "/api/reference")
        self.assertTrue(ref["ok"])
        self.assertIn("sharedResources", ref["markdown"])

    def test_run_rejects_unknown_action(self):
        status, out = self.request("POST", "/api/run", {"action": "explode"})
        self.assertEqual(status, 200)
        self.assertFalse(out["ok"])

    def test_run_test_action_is_accepted(self):
        self.desc.write_text(dump_model(STARTER), encoding="utf-8")
        status, out = self.request("POST", "/api/run", {"action": "test", "out": "build"})
        self.assertTrue(out["ok"], out.get("error"))
        for _ in range(300):
            status, job = self.request("GET", "/api/job")
            if not job["running"]:
                break
            time.sleep(0.1)
        self.assertFalse(job["running"])
        # no demo.appDir in the starter descriptor: the command explains itself and fails
        self.assertFalse(job["ok"])
        self.assertIn("demo.appDir", job["log"])

    def test_run_generate_job(self):
        self.desc.write_text(dump_model(STARTER), encoding="utf-8")
        status, out = self.request("POST", "/api/run", {"action": "generate", "out": "build"})
        self.assertTrue(out["ok"], out.get("error"))
        job = {"running": True}
        for _ in range(300):
            status, job = self.request("GET", "/api/job")
            if not job["running"]:
                break
            time.sleep(0.1)
        self.assertFalse(job["running"])
        self.assertTrue(job["ok"], job["log"])
        self.assertTrue(any((self.desc.parent / "build").rglob("plugin.xml")))


if __name__ == "__main__":
    unittest.main()
