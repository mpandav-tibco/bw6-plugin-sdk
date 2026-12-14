import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from palettekit.mcp_server import McpServer, TOOLS

DESCRIPTOR = """\
palette:
  name: McpTools
  displayName: MCP Tools
  package: com.example.bw.mcptools
  namespace: http://ns.example.com/bw/palette/mcptools
  version: 1.0.0
  provider: Example Corp
activities:
  - name: Hello
    description: Says hello
    kind: sync
    schema: inline
    properties:
      - name: greeting
        label: Greeting
        type: string
        default: Hello
    input:
      - name: name
        type: string
    output:
      - name: message
        type: string
"""


class McpDispatcherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.desc = self.root / "palette.yaml"
        self.desc.write_text(DESCRIPTOR, encoding="utf-8")
        self.server = McpServer(self.desc)

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, method, params=None, request_id=1):
        message = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        return self.server.handle(message)

    def call(self, name, arguments=None):
        return self.request("tools/call", {"name": name, "arguments": arguments or {}})

    def payload(self, response):
        self.assertIn("result", response, response)
        return json.loads(response["result"]["content"][0]["text"])

    def test_initialize_reports_protocol_and_tools_capability(self):
        response = self.request("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"},
        })
        result = response["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertEqual(result["capabilities"], {"tools": {}})
        self.assertEqual(result["serverInfo"]["name"], "palettekit")
        self.assertTrue(result["serverInfo"]["version"])

    def test_initialize_defaults_protocol_version(self):
        result = self.request("initialize", {})["result"]
        self.assertTrue(result["protocolVersion"])

    def test_initialized_notification_has_no_response(self):
        self.assertIsNone(self.server.handle(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_ping(self):
        self.assertEqual(self.request("ping")["result"], {})

    def test_tools_list_defines_all_tools(self):
        tools = self.request("tools/list")["result"]["tools"]
        names = {tool["name"] for tool in tools}
        self.assertEqual(names, {tool["name"] for tool in TOOLS})
        for expected in ("descriptor_read", "descriptor_write", "validate", "plan",
                         "preview", "schema", "generate", "build", "install", "test",
                         "files_list", "file_read", "file_write"):
            self.assertIn(expected, names)
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertTrue(tool["description"])

    def test_validate_uses_default_descriptor(self):
        out = self.payload(self.call("validate"))
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["palette"], "McpTools")
        self.assertEqual(out["activities"], ["Hello"])

    def test_validate_inline_yaml(self):
        out = self.payload(self.call("validate", {"yaml": DESCRIPTOR}))
        self.assertTrue(out["ok"], out)
        bad = self.call("validate", {"yaml": "palette: {}\n"})
        self.assertTrue(bad["result"].get("isError"))
        self.assertFalse(self.payload(bad)["ok"])

    def test_validate_rejects_two_sources(self):
        response = self.call("validate", {"path": str(self.desc), "yaml": DESCRIPTOR})
        self.assertEqual(response["error"]["code"], -32602)

    def test_schema_tool_returns_descriptor_schema(self):
        schema = json.loads(self.call("schema")["result"]["content"][0]["text"])
        self.assertIn("$defs", schema)
        self.assertIn("activities", schema["properties"])

    def test_descriptor_read_returns_yaml_and_parsed_model(self):
        out = self.payload(self.call("descriptor_read"))
        self.assertTrue(out["ok"], out)
        self.assertIn("McpTools", out["yaml"])
        self.assertEqual(out["model"]["activities"][0]["name"], "Hello")
        self.assertEqual(out["parsed"]["palette"]["name"], "McpTools")
        self.assertEqual(out["parsed"]["activities"][0]["kind"], "sync")

    def test_descriptor_read_missing_file_is_an_error(self):
        response = self.call("descriptor_read", {"path": "missing.yaml"})
        self.assertTrue(response["result"].get("isError"))
        self.assertFalse(self.payload(response)["ok"])

    def test_descriptor_write_validates_before_writing(self):
        target = self.root / "written.yaml"
        bad = self.call("descriptor_write", {"yaml": "palette: {}\n", "path": "written.yaml"})
        self.assertTrue(bad["result"].get("isError"))
        self.assertFalse(target.exists())
        good = self.call("descriptor_write", {"yaml": DESCRIPTOR, "path": "written.yaml"})
        self.assertTrue(self.payload(good)["ok"])
        self.assertEqual(target.read_text(encoding="utf-8"), DESCRIPTOR)

    def test_plan_tool(self):
        text = self.call("plan")["result"]["content"][0]["text"]
        self.assertIn("MCP Tools 1.0.0", text)
        self.assertIn("Activities (1)", text)

    def test_preview_tool(self):
        out = self.payload(self.call("preview"))
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["preview"]["palette"], "MCP Tools")
        activity = out["preview"]["activities"][0]
        self.assertEqual(activity["name"], "Hello")
        self.assertEqual(activity["input"][0]["name"], "name")
        self.assertEqual(activity["properties"][0]["label"], "Greeting")

    def test_file_tools_are_sandboxed(self):
        written = self.payload(self.call("file_write", {"path": "docs/notes.md",
                                                        "content": "# notes\n"}))
        self.assertTrue(written["ok"], written)
        read = self.payload(self.call("file_read", {"path": "docs/notes.md"}))
        self.assertEqual(read["content"], "# notes\n")
        listing = self.payload(self.call("files_list", {"dir": "docs"}))
        self.assertEqual([f["path"] for f in listing["files"]], ["docs/notes.md"])
        blocked_read = self.call("file_read", {"path": "../outside.md"})
        self.assertTrue(blocked_read["result"].get("isError"))
        blocked_write = self.call("file_write", {"path": "../escape.md", "content": "x"})
        self.assertTrue(blocked_write["result"].get("isError"))
        self.assertFalse((self.root.parent / "escape.md").exists())

    def test_unknown_method_is_jsonrpc_error(self):
        response = self.request("resources/list")
        self.assertEqual(response["error"]["code"], -32601)

    def test_unknown_tool_is_jsonrpc_error(self):
        response = self.call("does_not_exist")
        self.assertEqual(response["error"]["code"], -32602)

    def test_unknown_argument_is_invalid_params(self):
        response = self.call("schema", {"nope": True})
        self.assertEqual(response["error"]["code"], -32602)

    def test_malformed_arguments_is_invalid_params(self):
        response = self.request("tools/call", {"name": "validate", "arguments": []})
        self.assertEqual(response["error"]["code"], -32602)
        response = self.request("tools/call", {"arguments": {}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_parse_error(self):
        response = self.server.handle_line("{not json")
        self.assertEqual(response["error"]["code"], -32700)

    def test_invalid_request(self):
        self.assertEqual(self.server.handle([])["error"]["code"], -32600)
        self.assertEqual(self.server.handle({"id": 1})["error"]["code"], -32600)
        self.assertEqual(self.server.handle_line("[]")["error"]["code"], -32600)


class McpEndToEndTest(unittest.TestCase):
    def test_stdio_session(self):
        repo_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            desc = Path(td) / "palette.yaml"
            desc.write_text(DESCRIPTOR, encoding="utf-8")
            requests = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                            "clientInfo": {"name": "test", "version": "1.0"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                 "params": {"name": "validate", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                 "params": {"name": "schema", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                 "params": {"name": "descriptor_read", "arguments": {}}},
            ]
            payload = "".join(json.dumps(request) + "\n" for request in requests)
            proc = subprocess.run(
                [sys.executable, "-c",
                 "import sys; from palettekit.cli import main; sys.exit(main(sys.argv[1:]))",
                 "mcp", "-d", str(desc)],
                input=payload, capture_output=True, text=True, timeout=60,
                cwd=str(repo_root),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
            self.assertEqual([response["id"] for response in responses], [1, 2, 3, 4, 5])
            self.assertEqual(responses[0]["result"]["serverInfo"]["name"], "palettekit")
            tool_names = {tool["name"] for tool in responses[1]["result"]["tools"]}
            self.assertIn("descriptor_write", tool_names)
            validate = json.loads(responses[2]["result"]["content"][0]["text"])
            self.assertTrue(validate["ok"], validate)
            schema = json.loads(responses[3]["result"]["content"][0]["text"])
            self.assertIn("$defs", schema)
            read = json.loads(responses[4]["result"]["content"][0]["text"])
            self.assertTrue(read["ok"], read)
            self.assertIn("McpTools", read["yaml"])


if __name__ == "__main__":
    unittest.main()
