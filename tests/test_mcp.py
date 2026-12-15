import io
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from palettekit.cli_process import ProcessResult
from palettekit.mcp_server import (
    DEFAULT_PROTOCOL_VERSION,
    MAX_DESCRIPTOR_BYTES,
    NOT_INITIALIZED,
    TOOLS,
    McpServer,
    ToolResult,
    serve,
)
from tests.bwenv import clean_env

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
        self._initialized = False
        # BW_HOME in the developer's shell must not decide what these tests see.
        self._env = clean_env()
        self._env.__enter__()

    def tearDown(self):
        self._env.__exit__(None, None, None)
        self.tmp.cleanup()

    def initialize(self):
        self._initialized = True
        return self.server.handle(
            {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})

    def request(self, method, params=None, request_id=1):
        if method not in ("initialize", "ping") and not self._initialized:
            self.initialize()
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
        self.assertEqual(result["protocolVersion"], DEFAULT_PROTOCOL_VERSION)

    def test_initialize_negotiates_supported_protocol_versions(self):
        for version in ("2024-11-05", "2025-03-26", "2025-06-18"):
            server = McpServer(self.desc)
            result = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                    "params": {"protocolVersion": version}})["result"]
            self.assertEqual(result["protocolVersion"], version)
        server = McpServer(self.desc)
        result = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                "params": {"protocolVersion": "1999-01-01"}})["result"]
        self.assertEqual(result["protocolVersion"], DEFAULT_PROTOCOL_VERSION)

    def test_initialize_rejects_non_object_params(self):
        response = self.request("initialize", ["2025-06-18"])
        self.assertEqual(response["error"]["code"], -32602)

    def test_requests_before_initialize_are_rejected(self):
        server = McpServer(self.desc)
        for message in (
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "schema", "arguments": {}}},
        ):
            response = server.handle(message)
            self.assertEqual(response["error"]["code"], NOT_INITIALIZED, message)
        # ping is the one request allowed before initialize.
        self.assertEqual(server.handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"],
                         {})

    def test_second_initialize_is_rejected(self):
        self.assertIn("result", self.request("initialize", {}))
        response = self.request("initialize", {})
        self.assertEqual(response["error"]["code"], -32600)
        self.assertIn("already", response["error"]["message"])

    def test_initialize_notification_does_not_initialize(self):
        server = McpServer(self.desc)
        self.assertIsNone(server.handle({"jsonrpc": "2.0", "method": "initialize",
                                         "params": {}}))
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(response["error"]["code"], NOT_INITIALIZED)

    def test_initialized_notification_has_no_response(self):
        self.assertIsNone(self.server.handle(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertIsNone(self.server.handle(
            {"jsonrpc": "2.0", "method": "notifications/cancelled",
             "params": {"requestId": 1}}))

    def test_unknown_notification_is_ignored(self):
        self.assertIsNone(self.server.handle(
            {"jsonrpc": "2.0", "method": "notifications/something-new"}))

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

    def test_descriptor_write_refuses_non_yaml_targets(self):
        response = self.call("descriptor_write", {"yaml": DESCRIPTOR, "path": "notes.md"})
        self.assertEqual(response["error"]["code"], -32602)
        self.assertFalse((self.root / "notes.md").exists())
        response = self.call("descriptor_write", {"yaml": DESCRIPTOR, "path": "written.yml"})
        self.assertTrue(self.payload(response)["ok"])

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
        blocked_list = self.call("files_list", {"dir": ".."})
        self.assertTrue(blocked_list["result"].get("isError"))
        absolute = self.call("file_read", {"path": "/etc/hosts"})
        self.assertTrue(absolute["result"].get("isError"))

    def test_file_read_rejects_symlink_escape(self):
        secret = self.root.parent / "mcp_secret.txt"
        secret.write_text("secret", encoding="utf-8")
        link = self.root / "link.txt"
        try:
            link.symlink_to(secret)
        except (OSError, NotImplementedError):
            secret.unlink()
            self.skipTest("symlinks are not available (Windows needs a privilege)")
        try:
            response = self.call("file_read", {"path": "link.txt"})
            self.assertTrue(response["result"].get("isError"))
            self.assertNotIn("secret", response["result"]["content"][0]["text"])
        finally:
            secret.unlink()

    def test_descriptor_paths_are_sandboxed(self):
        outside = self.root.parent / "outside.yaml"
        outside.write_text(DESCRIPTOR, encoding="utf-8")
        try:
            read = self.call("descriptor_read", {"path": str(outside)})
            self.assertEqual(read["error"]["code"], -32602)
            self.assertNotIn("McpTools", json.dumps(read))
            write = self.call("descriptor_write", {"yaml": DESCRIPTOR, "path": "../escape.yaml"})
            self.assertEqual(write["error"]["code"], -32602)
            self.assertFalse((self.root.parent / "escape.yaml").exists())
        finally:
            outside.unlink()

    def test_descriptor_path_inside_root_is_allowed(self):
        inside = self.root / "alternate.yaml"
        inside.write_text(DESCRIPTOR, encoding="utf-8")
        out = self.payload(self.call("validate", {"path": str(inside)}))
        self.assertTrue(out["ok"], out)
        out = self.payload(self.call("descriptor_read", {"path": "alternate.yaml"}))
        self.assertTrue(out["ok"], out)

    def test_configured_descriptor_is_allowed_outside_root(self):
        sandbox = self.root / "sandbox"
        sandbox.mkdir()
        server = McpServer(self.desc, root=sandbox)
        server.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {}})
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "descriptor_read", "arguments": {}}})
        self.assertTrue(json.loads(response["result"]["content"][0]["text"])["ok"])
        response = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                  "params": {"name": "descriptor_read",
                                             "arguments": {"path": str(self.desc)}}})
        self.assertTrue(json.loads(response["result"]["content"][0]["text"])["ok"])
        response = server.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                  "params": {"name": "descriptor_read",
                                             "arguments": {"path": "../other.yaml"}}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_output_paths_are_sandboxed(self):
        for name in ("generate", "build", "install", "test"):
            arguments = {"out": "../generated"}
            if name in ("build", "install"):
                arguments["bwHome"] = "/opt/bw"
            response = self.call(name, arguments)
            self.assertEqual(response["error"]["code"], -32602, name)
        response = self.call("test", {"reportOut": "../report.xml"})
        self.assertEqual(response["error"]["code"], -32602)

    def test_cli_tool_argv_mapping(self):
        calls = []

        def fake_run_cli(argv, cwd, timeout=None):
            calls.append((argv, cwd, timeout))
            return ToolResult("ran")

        self.server._run_cli = fake_run_cli
        self.call("generate", {"out": "build"})
        argv, cwd, _ = calls[-1]
        self.assertEqual(argv[0], "generate")
        self.assertEqual(argv[argv.index("-d") + 1], str(self.desc.resolve()))
        self.assertEqual(argv[argv.index("-o") + 1], str((self.root / "build").resolve()))
        self.assertEqual(cwd, self.desc.resolve().parent)
        self.call("test", {"out": "build", "port": 8091, "timeout": 60, "dryRun": True})
        argv, _, timeout = calls[-1]
        self.assertEqual(argv[argv.index("--port") + 1], "8091")
        self.assertEqual(argv[argv.index("--timeout") + 1], "60")
        self.assertIn("--dry-run", argv)
        self.assertGreaterEqual(timeout, 180)

    def test_cli_timeout_and_cancellation_are_reported(self):
        with mock.patch("palettekit.mcp_server.run_cli_process",
                        return_value=ProcessResult(None, "partial output", timed_out=True)):
            response = self.call("generate", {"out": "build"})
        self.assertTrue(response["result"].get("isError"))
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertIn("timed out", payload["error"])
        self.assertEqual(payload["output"], "partial output")

        with mock.patch("palettekit.mcp_server.run_cli_process",
                        return_value=ProcessResult(None, "", cancelled=True)):
            response = self.call("generate", {"out": "build"})
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertTrue(payload["cancelled"])

    def test_cli_call_receives_the_cancellation_token(self):
        token = threading.Event()
        seen = {}

        def fake_process(argv, cwd, timeout, cancel=None):
            seen["cancel"] = cancel
            return ProcessResult(0, "done")

        with mock.patch("palettekit.mcp_server.run_cli_process", side_effect=fake_process):
            self.initialize()
            self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "generate",
                                           "arguments": {"out": "build"}}},
                               cancel=token)
        self.assertIs(seen["cancel"], token)

    def test_test_tool_argument_ranges(self):
        for arguments in ({"port": 0}, {"port": 70000}, {"timeout": 0}, {"timeout": -5}):
            response = self.call("test", arguments)
            self.assertEqual(response["error"]["code"], -32602, arguments)

    def test_build_requires_bw_home(self):
        response = self.call("build", {"out": "build"})
        self.assertTrue(response["result"].get("isError"))
        self.assertIn("bwHome", json.loads(response["result"]["content"][0]["text"])["error"])

    def test_build_falls_back_to_bw_home_from_the_environment(self):
        with clean_env(BW_HOME="/opt/bw"), \
                mock.patch("palettekit.mcp_server.run_cli_process",
                           return_value=ProcessResult(0, "ok")) as run:
            response = self.call("build", {"out": "build"})
        self.assertFalse(response["result"].get("isError"), response)
        argv = run.call_args[0][0]
        self.assertIn("--bw-home", argv)
        # the CLI argument is normalised to the platform path style
        self.assertEqual(Path(argv[argv.index("--bw-home") + 1]), Path("/opt/bw"))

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
        for scalar in ("42", '"hello"', "null", "true"):
            self.assertEqual(self.server.handle_line(scalar)["error"]["code"], -32600, scalar)

    def test_invalid_id_is_invalid_request(self):
        for bad_id in ({"nested": 1}, [1], True):
            response = self.server.handle({"jsonrpc": "2.0", "id": bad_id, "method": "ping"})
            self.assertEqual(response["error"]["code"], -32600, bad_id)
            self.assertIsNone(response["id"])

    def test_batch_is_rejected_consistently(self):
        # MCP 2025-06-18 removed JSON-RPC batching; one behavior for all versions.
        response = self.server.handle_line(json.dumps([
            {"jsonrpc": "2.0", "id": 10, "method": "ping"},
            {"jsonrpc": "2.0", "id": 11, "method": "ping"},
        ]))
        self.assertEqual(response["error"]["code"], -32600)
        self.assertIn("batch", response["error"]["message"])
        self.assertIsNone(response["id"])
        # Nothing in the batch was executed.
        self.assertEqual(self.server.handle({"jsonrpc": "2.0", "id": 12,
                                             "method": "ping"})["result"], {})
        self.assertIsNone(self.server.handle_line(json.dumps(
            {"jsonrpc": "2.0", "method": "notifications/initialized"})))

    def test_descriptor_reads_are_size_capped(self):
        big = self.root / "big.yaml"
        big.write_text("palette: {}\n" + "#" * (MAX_DESCRIPTOR_BYTES + 1), encoding="utf-8")
        for tool in ("descriptor_read", "preview", "validate"):
            response = self.call(tool, {"path": "big.yaml"})
            self.assertTrue(response["result"].get("isError"), tool)
            payload = json.loads(response["result"]["content"][0]["text"])
            self.assertIn("too large", payload["error"], tool)

    def test_inline_yaml_is_size_capped(self):
        response = self.call("validate", {"yaml": "#" * (MAX_DESCRIPTOR_BYTES + 1)})
        self.assertTrue(response["result"].get("isError"))
        payload = json.loads(response["result"]["content"][0]["text"])
        self.assertIn("too large", payload["error"])

    def test_bw_home_is_intentionally_not_sandboxed(self):
        calls = []

        def fake_run_cli(argv, cwd, timeout=None):
            calls.append(argv)
            return ToolResult("ran")

        self.server._run_cli = fake_run_cli
        response = self.call("generate", {"out": "build", "bwHome": "/opt/bw6"})
        self.assertIn("result", response)
        self.assertIn(str(Path("/opt/bw6")), calls[-1])

    def test_tools_call_notification_never_runs_a_tool(self):
        called = []
        self.server._handlers["schema"] = lambda arguments: called.append(arguments)
        self.assertIsNone(self.server.handle(
            {"jsonrpc": "2.0", "method": "tools/call",
             "params": {"name": "schema", "arguments": {}}}))
        self.assertEqual(called, [])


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
                cwd=str(repo_root), check=False,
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


class McpStdioTest(unittest.TestCase):
    def test_tool_output_never_reaches_protocol_stdout(self):
        class NoisyServer:
            def __init__(self, *args, **kwargs):
                pass

            def handle(self, message, cancel=None):
                print("noise from a tool")
                return None

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch("palettekit.mcp_server.McpServer", NoisyServer), \
                mock.patch.object(sys, "stderr", stderr):
            serve(stdin=io.StringIO("{}\n"), stdout=stdout)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("noise from a tool", stderr.getvalue())

    def test_batch_is_rejected_on_the_stdio_transport(self):
        stdout = io.StringIO()
        serve(stdin=io.StringIO(json.dumps([
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
        ]) + "\n"), stdout=stdout)
        response = json.loads(stdout.getvalue())
        self.assertEqual(response["error"]["code"], -32600)

    def test_non_object_and_malformed_lines_get_error_responses(self):
        stdout = io.StringIO()
        serve(stdin=io.StringIO("42\n{}\n{not json\n"), stdout=stdout)
        responses = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(sorted(response["error"]["code"] for response in responses),
                         [-32700, -32600, -32600])
        self.assertTrue(all(response["id"] is None for response in responses))

    def test_responses_follow_request_order(self):
        class OrderedServer:
            def __init__(self, *args, **kwargs):
                pass

            def handle(self, message, cancel=None):
                if message.get("method") == "tools/call":
                    if message["id"] == 1:
                        time.sleep(0.1)
                    return {"jsonrpc": "2.0", "id": message["id"], "result": {}}
                return None

        lines = "".join(
            json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "tools/call",
                        "params": {"name": "x"}}) + "\n"
            for request_id in (1, 2))
        stdout = io.StringIO()
        with mock.patch("palettekit.mcp_server.McpServer", OrderedServer):
            serve(stdin=io.StringIO(lines), stdout=stdout)
        ids = [json.loads(line)["id"] for line in stdout.getvalue().splitlines()]
        self.assertEqual(ids, [1, 2])

    def test_cancellation_stops_the_tool_and_drops_the_response(self):
        started = threading.Event()
        stopped = threading.Event()

        class BlockingServer:
            def __init__(self, *args, **kwargs):
                pass

            def handle(self, message, cancel=None):
                if message.get("method") != "tools/call":
                    return None
                started.set()
                deadline = time.time() + 5
                while not (cancel and cancel.is_set()) and time.time() < deadline:
                    time.sleep(0.01)
                stopped.set()
                return {"jsonrpc": "2.0", "id": message["id"], "result": {}}

        class GatedInput:
            """Yield the cancellation only once the tool is actually running."""

            def __init__(self, first, second, gate):
                self.first = first
                self.second = second
                self.gate = gate

            def __iter__(self):
                yield self.first
                self.gate.wait(5)
                yield self.second

        call = json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                           "params": {"name": "x"}}) + "\n"
        cancel = json.dumps({"jsonrpc": "2.0", "method": "notifications/cancelled",
                             "params": {"requestId": 7}}) + "\n"
        stdout = io.StringIO()
        with mock.patch("palettekit.mcp_server.McpServer", BlockingServer):
            serve(stdin=GatedInput(call, cancel, started), stdout=stdout)
        self.assertTrue(stopped.is_set(), "cancellation never reached the tool")
        self.assertEqual(stdout.getvalue(), "")

    def test_broken_pipe_on_client_disconnect_is_swallowed(self):
        class BrokenSink:
            def write(self, text):
                raise BrokenPipeError()

            def flush(self):
                pass

        request = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n"
        serve(stdin=io.StringIO(request), stdout=BrokenSink())  # must not raise


if __name__ == "__main__":
    unittest.main()
