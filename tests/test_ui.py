import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from palettekit.ui.server import STARTER, dump_model, make_handler, preview_structure, validate_text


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

    def request(self, method, path, body=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = json.dumps(body) if body is not None else None
        headers = {"Content-Type": "application/json"} if payload else {}
        conn.request(method, path, payload, headers)
        res = conn.getresponse()
        data = json.loads(res.read() or b"{}")
        conn.close()
        return res.status, data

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

    def test_workspace_generation_and_file_read(self):
        status, out = self.request("POST", "/api/workspace", {"model": STARTER})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out.get("error"))
        paths = [f["path"] for f in out["files"]]
        target = next(p for p in paths if p.endswith("plugin.xml"))
        status, file = self.request("GET", "/api/workspace/file?path=" + quote(target))
        self.assertEqual(status, 200)
        self.assertTrue(file["ok"], file.get("error"))
        self.assertIn("plugin", file["content"])
        status, blocked = self.request("GET", "/api/workspace/file?path=../palette.yaml")
        self.assertEqual(status, 200)
        self.assertFalse(blocked["ok"])


if __name__ == "__main__":
    unittest.main()
