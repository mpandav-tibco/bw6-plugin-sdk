"""Model Context Protocol (MCP) server for PaletteKit.

``palettekit mcp`` speaks JSON-RPC 2.0 over stdio using MCP's stdio framing
(newline-delimited JSON, not the LSP ``Content-Length`` framing), so AI
clients can read/write/validate descriptors, preview the designer structure,
plan, generate, build, install, test and manage project files.

Standard library only. Long-running pipeline steps are executed synchronously
through the existing CLI so their output and exit code come back in the tool
result.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TextIO

import yaml

from . import __version__
from .descriptor import load
from .descriptor_schema import descriptor_schema, semantic_errors
from .plan import format_plan
from .ui.server import (
    _state,  # shared with the designer: YAML + model + validation state
    preview_structure,
    project_tree,
    read_project_file,
    validate_text,
    write_project_file,
)

SERVER_NAME = "palettekit"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[-1]
MAX_OUTPUT = 200_000
DEFAULT_TOOL_TIMEOUT = 3600


def _tool_timeout() -> int:
    """Overall per-command timeout; override with PALETTEKIT_MCP_TIMEOUT."""
    try:
        return max(1, int(os.environ.get("PALETTEKIT_MCP_TIMEOUT", DEFAULT_TOOL_TIMEOUT)))
    except ValueError:
        return DEFAULT_TOOL_TIMEOUT


class RpcError(Exception):
    """A JSON-RPC error raised while handling a request."""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class ToolResult:
    text: str
    is_error: bool = False

    def as_content(self) -> dict:
        result: dict = {"content": [{"type": "text", "text": self.text}]}
        if self.is_error:
            result["isError"] = True
        return result


def _json_result(payload: dict) -> ToolResult:
    ok = payload.get("ok", True) is not False
    return ToolResult(json.dumps(payload, indent=2, default=str), not ok)


def _jsonable(value):
    """Make ``dataclasses.asdict`` output JSON-safe (Path -> str)."""
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def _error_response(request_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
}


def _validate_arguments(tool: dict, arguments: dict) -> None:
    schema = tool["inputSchema"]
    properties = schema.get("properties", {})
    for key in schema.get("required", []):
        if key not in arguments:
            raise RpcError(-32602, f"{tool['name']}: missing required argument '{key}'")
    for key, value in arguments.items():
        if key not in properties:
            raise RpcError(-32602, f"{tool['name']}: unknown argument '{key}'")
        spec = properties[key]
        expected = spec.get("type")
        check = _TYPE_CHECKS.get(expected)
        if check is not None and not check(value):
            raise RpcError(-32602, f"{tool['name']}: argument '{key}' must be of type {expected}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            minimum = spec.get("minimum")
            maximum = spec.get("maximum")
            if minimum is not None and value < minimum:
                raise RpcError(-32602, f"{tool['name']}: argument '{key}' must be >= {minimum}")
            if maximum is not None and value > maximum:
                raise RpcError(-32602, f"{tool['name']}: argument '{key}' must be <= {maximum}")


def _valid_id(value: Any) -> bool:
    """JSON-RPC ids are strings, numbers or null (booleans are not numbers)."""
    return value is None or isinstance(value, str) or (
        isinstance(value, (int, float)) and not isinstance(value, bool))


_PATH_ARG = {
    "type": "string",
    "description": "Descriptor path, absolute or relative to the palette project directory. "
                   "Defaults to the descriptor the server was started with (palette.yaml). "
                   "Must resolve inside the project directory.",
}
_OUT_ARG = {"type": "string", "description": "Output directory for generated/build artifacts."}
_BW_ARG = {
    "type": "string",
    "description": "BW6 installation directory. Falls back to the BW_HOME environment variable.",
}


def _tool(name: str, description: str, properties: dict | None = None,
          required: tuple[str, ...] = ()) -> dict:
    schema: dict = {"type": "object", "properties": properties or {},
                    "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return {"name": name, "description": description, "inputSchema": schema}


TOOLS = [
    _tool(
        "descriptor_read",
        "Read the current descriptor: the raw YAML, the JSON document view and the parsed "
        "PaletteKit model (palette, activities, shared resources).",
        {"path": _PATH_ARG},
    ),
    _tool(
        "descriptor_write",
        "Validate a descriptor YAML document with the real parser and the descriptor JSON "
        "Schema, then write it atomically. Invalid documents are never written.",
        {"yaml": {"type": "string", "description": "Full descriptor YAML document."},
         "path": _PATH_ARG},
        ("yaml",),
    ),
    _tool(
        "validate",
        "Validate a descriptor from disk or inline YAML. Returns ok plus the palette summary "
        "on success and the parser/schema errors on failure.",
        {"path": _PATH_ARG,
         "yaml": {"type": "string", "description": "Inline descriptor YAML instead of a file."}},
    ),
    _tool(
        "plan",
        "Show the generation plan for a descriptor: activities, schema modes, shared "
        "resources and the Eclipse bundles that would be generated.",
        {"path": _PATH_ARG},
    ),
    _tool(
        "preview",
        "Preview the Studio UI the descriptor would generate: shared-resource sections, "
        "field controls and activity input/output/fault/property tabs.",
        {"path": _PATH_ARG},
    ),
    _tool(
        "schema",
        "Return the descriptor JSON Schema - the canonical palette.yaml vocabulary used by "
        "validation, the designer and the generators.",
    ),
    _tool(
        "generate",
        "Render the Eclipse design/model/runtime projects (and shared resources) for a "
        "descriptor without compiling them.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "build",
        "Generate, compile, jar and publish the palette p2 repository. Does not install into "
        "Studio - call 'install' afterwards. Needs a BW6 installation.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "install",
        "Install the built palette into BW6 and Business Studio (p2 profile update). Needs a "
        "BW6 installation.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "test",
        "Run the descriptor's demo BW application test suite through the headless engine, or "
        "prepare the suite and print instructions when no BW home is available.",
        {
            "path": _PATH_ARG,
            "out": {"type": "string", "description": "Directory for the prepared suite XML "
                                                     "(default: build)."},
            "bwHome": _BW_ARG,
            "workspace": {"type": "string",
                          "description": "Studio workspace with a runtime target (optional)."},
            "port": {"type": "integer", "minimum": 1, "maximum": 65535,
                     "description": "Engine HTTP port (default 8090)."},
            "timeout": {"type": "integer", "minimum": 1,
                        "description": "Seconds to wait for the application (default 300)."},
            "suiteXml": {"type": "string",
                         "description": "Use this test-suite XML instead of generating one."},
            "reportOut": {"type": "string",
                          "description": "Write the engine test report to this file."},
            "dryRun": {"type": "boolean",
                       "description": "Prepare the suite and print the command without "
                                      "starting the engine."},
        },
    ),
    _tool(
        "files_list",
        "List files in the palette project directory. Sandboxed to the tool root (the "
        "descriptor's parent by default).",
        {"dir": {"type": "string",
                 "description": "Subdirectory relative to the project root. Defaults to the root."}},
    ),
    _tool(
        "file_read",
        "Read a text file from the palette project directory. Sandboxed to the tool root.",
        {"path": {"type": "string", "description": "File path relative to the project root."}},
        ("path",),
    ),
    _tool(
        "file_write",
        "Write a text file inside the palette project directory (same extension allowlist as "
        "the designer UI). Sandboxed to the tool root.",
        {"path": {"type": "string", "description": "File path relative to the project root."},
         "content": {"type": "string", "description": "File content."}},
        ("path", "content"),
    ),
]


class McpServer:
    """Request dispatcher for the MCP server (transport-independent)."""

    def __init__(self, descriptor: str | Path = "palette.yaml",
                 root: str | Path | None = None):
        self.descriptor = Path(descriptor).expanduser()
        self.root = Path(root).expanduser() if root is not None else self.descriptor.parent
        self.timeout = _tool_timeout()
        self._handlers = {
            "descriptor_read": self._tool_descriptor_read,
            "descriptor_write": self._tool_descriptor_write,
            "validate": self._tool_validate,
            "plan": self._tool_plan,
            "preview": self._tool_preview,
            "schema": self._tool_schema,
            "generate": self._tool_generate,
            "build": self._tool_build,
            "install": self._tool_install,
            "test": self._tool_test,
            "files_list": self._tool_files_list,
            "file_read": self._tool_file_read,
            "file_write": self._tool_file_write,
        }

    # -- paths -----------------------------------------------------------

    def _root(self) -> Path:
        return self.root.resolve()

    def _configured_descriptor(self) -> Path:
        descriptor = self.descriptor
        if not descriptor.is_absolute():
            descriptor = Path.cwd() / descriptor
        return descriptor.resolve()

    def _sandboxed_path(self, value: str, label: str) -> str:
        """Resolve a client-supplied path and require it to stay under the tool root."""
        root = self._root()
        path = Path(value).expanduser()
        if not path.is_absolute():
            path = root / path
        path = path.resolve()
        if not path.is_relative_to(root):
            raise RpcError(-32602, f"{label} escapes the palette project directory: {value}")
        return str(path)

    def _descriptor_path(self, path: str | None = None) -> Path:
        configured = self._configured_descriptor()
        if not path:
            return configured
        root = self._root()
        candidate = Path(path).expanduser()
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve()
        # The descriptor configured on the command line is trusted even when an
        # explicit --root points somewhere else; everything else stays in root.
        if candidate != configured and not candidate.is_relative_to(root):
            raise RpcError(-32602,
                           f"descriptor path escapes the palette project directory: {path}")
        return candidate

    def _descriptor_args(self, arguments: dict) -> list[str]:
        return ["-d", str(self._descriptor_path(arguments.get("path")))]

    def _bw_home(self, arguments: dict) -> str | None:
        value = arguments.get("bwHome") or os.environ.get("BW_HOME")
        return str(Path(value).expanduser()) if value else None

    # -- validation ------------------------------------------------------

    @staticmethod
    def _check_yaml(text: str) -> tuple[bool, str]:
        """Parse YAML with the real descriptor parser, then check the JSON Schema."""
        ok, error = validate_text(text)
        if not ok:
            return False, error
        data = yaml.safe_load(text) or {}
        errors = semantic_errors(data if isinstance(data, dict) else {})
        if errors:
            return False, "; ".join(errors)
        return True, ""

    # -- MCP methods -----------------------------------------------------

    def _initialize(self, params) -> dict:
        if params is None:
            params = {}
        if not isinstance(params, dict):
            raise RpcError(-32602, "initialize params must be an object")
        version = params.get("protocolVersion")
        if not isinstance(version, str) or version not in SUPPORTED_PROTOCOL_VERSIONS:
            # MCP: answer with a version we support when the client's is unknown.
            version = DEFAULT_PROTOCOL_VERSION
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": __version__},
        }

    def _tools_call(self, params) -> dict:
        if not isinstance(params, dict):
            raise RpcError(-32602, "tools/call params must be an object")
        name = params.get("name")
        if not isinstance(name, str) or not name:
            raise RpcError(-32602, "tools/call requires a tool name")
        tool = next((item for item in TOOLS if item["name"] == name), None)
        handler = self._handlers.get(name)
        if tool is None or handler is None:
            raise RpcError(-32602, f"Unknown tool: {name}")
        arguments = params.get("arguments", {})
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise RpcError(-32602, "tool arguments must be an object")
        _validate_arguments(tool, arguments)
        try:
            result = handler(arguments)
        except RpcError:
            raise
        except Exception as e:  # noqa: BLE001 - reported inside the tool result
            result = ToolResult(f"error: {e}", True)
        return result.as_content()

    def handle(self, message: Any) -> dict | None:
        """Dispatch one JSON-RPC message. Returns None for notifications."""
        if not isinstance(message, dict):
            return _error_response(None, -32600, "Invalid Request: expected a JSON object")
        request_id = message.get("id")
        if "id" in message and not _valid_id(request_id):
            return _error_response(None, -32600,
                                   "Invalid Request: id must be a string, number or null")
        if message.get("jsonrpc") != "2.0":
            return _error_response(request_id, -32600,
                                   "Invalid Request: jsonrpc must be '2.0'")
        method = message.get("method")
        if not isinstance(method, str) or not method:
            return _error_response(request_id, -32600,
                                   "Invalid Request: method must be a string")
        notification = "id" not in message
        params = message.get("params", {})
        try:
            if method == "initialize":
                result = self._initialize(params)
            elif method in ("notifications/initialized", "notifications/cancelled"):
                return None
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                result = self._tools_call(params)
            else:
                if notification:
                    return None
                return _error_response(request_id, -32601, f"Method not found: {method}")
        except RpcError as e:
            if notification:
                return None
            return _error_response(request_id, e.code, e.message)
        except Exception as e:  # noqa: BLE001 - never crash the stdio loop
            if notification:
                return None
            return _error_response(request_id, -32603, f"Internal error: {e}")
        if notification:
            return None
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def handle_line(self, line: str):
        """Parse and dispatch one newline-delimited JSON message."""
        text = line.strip()
        if not text:
            return None
        try:
            message = json.loads(text)
        except json.JSONDecodeError as e:
            return _error_response(None, -32700, f"Parse error: {e}")
        if isinstance(message, list):
            if not message:
                return _error_response(None, -32600, "Invalid Request: empty batch")
            responses = [r for r in (self.handle(item) for item in message) if r is not None]
            return responses or None
        return self.handle(message)

    # -- tool implementations -------------------------------------------

    def _tool_descriptor_read(self, arguments: dict) -> ToolResult:
        path = self._descriptor_path(arguments.get("path"))
        if not path.is_file():
            return _json_result({"ok": False, "path": str(path),
                                 "error": "descriptor not found"})
        state = _state(path)
        payload = {"ok": state["ok"], "path": str(path), "yaml": state["yaml"],
                   "model": state["model"]}
        if state.get("error"):
            payload["error"] = state["error"]
        if state["ok"]:
            payload["parsed"] = _jsonable(asdict(load(path)))
        return _json_result(payload)

    def _tool_descriptor_write(self, arguments: dict) -> ToolResult:
        text = arguments["yaml"]
        ok, error = self._check_yaml(text)
        if not ok:
            return _json_result({"ok": False, "error": error})
        path = self._descriptor_path(arguments.get("path"))
        if path != self._configured_descriptor() and path.suffix.lower() not in (".yaml", ".yml"):
            raise RpcError(-32602, "descriptor_write only writes .yaml/.yml files")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
        return _json_result({"ok": True, "path": str(path)})

    def _tool_validate(self, arguments: dict) -> ToolResult:
        has_yaml = "yaml" in arguments
        has_path = "path" in arguments
        if has_yaml and has_path:
            raise RpcError(-32602, "validate takes either 'path' or 'yaml', not both")
        if has_yaml:
            ok, error = self._check_yaml(arguments["yaml"])
            payload: dict = {"ok": ok, "source": "yaml"}
            if not ok:
                payload["error"] = error
            return _json_result(payload)
        path = self._descriptor_path(arguments.get("path"))
        if not path.is_file():
            return _json_result({"ok": False, "path": str(path),
                                 "error": "descriptor not found"})
        ok, error = self._check_yaml(path.read_text(encoding="utf-8"))
        payload = {"ok": ok, "path": str(path)}
        if ok:
            descriptor = load(path)
            payload.update({
                "palette": descriptor.palette.name,
                "version": descriptor.palette.version,
                "activities": [a.name for a in descriptor.activities],
                "sharedResources": [s.name for s in descriptor.shared_resources],
            })
        else:
            payload["error"] = error
        return _json_result(payload)

    def _tool_plan(self, arguments: dict) -> ToolResult:
        path = self._descriptor_path(arguments.get("path"))
        try:
            descriptor = load(path)
        except Exception as e:  # noqa: BLE001 - surfaced to the client
            return ToolResult(f"error: {e}", True)
        return ToolResult(format_plan(descriptor), False)

    def _tool_preview(self, arguments: dict) -> ToolResult:
        path = self._descriptor_path(arguments.get("path"))
        if not path.is_file():
            return _json_result({"ok": False, "path": str(path),
                                 "error": "descriptor not found"})
        state = _state(path)
        payload: dict = {"ok": state["ok"], "path": str(path)}
        if state["ok"]:
            payload["preview"] = preview_structure(state["model"])
        else:
            payload["error"] = state.get("error") or "invalid descriptor"
        return _json_result(payload)

    def _tool_schema(self, arguments: dict) -> ToolResult:
        return ToolResult(json.dumps(descriptor_schema(), indent=2), False)

    def _run_cli(self, argv: list[str], cwd: Path, timeout: int | None = None) -> ToolResult:
        """Run a palettekit CLI command synchronously and capture its output."""
        command = [
            sys.executable, "-c",
            "import sys; from palettekit.cli import main; sys.exit(main(sys.argv[1:]))",
            *argv,
        ]
        env = dict(os.environ)
        package_root = str(Path(__file__).resolve().parent.parent)
        env["PYTHONPATH"] = package_root + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        limit = timeout or self.timeout
        try:
            proc = subprocess.run(command, cwd=str(cwd), env=env, capture_output=True,
                                  text=True, errors="replace", stdin=subprocess.DEVNULL,
                                  timeout=limit)
        except subprocess.TimeoutExpired:
            return _json_result({"ok": False, "command": " ".join(argv),
                                 "error": f"command timed out after {limit}s"})
        except OSError as e:
            return ToolResult(f"error: {e}", True)
        output = (proc.stdout or "") + (proc.stderr or "")
        if len(output) > MAX_OUTPUT:
            half = MAX_OUTPUT // 2
            output = output[:half] + "\n... [output truncated] ...\n" + output[-half:]
        return _json_result({"ok": proc.returncode == 0, "exitCode": proc.returncode,
                             "command": " ".join(argv), "output": output})

    def _tool_generate(self, arguments: dict) -> ToolResult:
        descriptor = self._descriptor_path(arguments.get("path"))
        out = self._sandboxed_path(arguments["out"], "output path")
        argv = ["generate", *self._descriptor_args(arguments), "-o", out]
        bw_home = self._bw_home(arguments)
        if bw_home:
            argv += ["--bw-home", bw_home]
        return self._run_cli(argv, descriptor.parent)

    def _tool_build(self, arguments: dict) -> ToolResult:
        bw_home = self._bw_home(arguments)
        if not bw_home:
            return _json_result({"ok": False, "error": "bwHome is required (or set BW_HOME)"})
        descriptor = self._descriptor_path(arguments.get("path"))
        out = self._sandboxed_path(arguments["out"], "output path")
        argv = ["build", *self._descriptor_args(arguments), "-o", out,
                "--bw-home", bw_home, "--no-install"]
        return self._run_cli(argv, descriptor.parent)

    def _tool_install(self, arguments: dict) -> ToolResult:
        bw_home = self._bw_home(arguments)
        if not bw_home:
            return _json_result({"ok": False, "error": "bwHome is required (or set BW_HOME)"})
        descriptor = self._descriptor_path(arguments.get("path"))
        out = self._sandboxed_path(arguments["out"], "output path")
        argv = ["install", *self._descriptor_args(arguments), "-o", out,
                "--bw-home", bw_home]
        return self._run_cli(argv, descriptor.parent)

    def _tool_test(self, arguments: dict) -> ToolResult:
        descriptor = self._descriptor_path(arguments.get("path"))
        out = self._sandboxed_path(arguments.get("out") or "build", "output path")
        argv = ["test", *self._descriptor_args(arguments), "-o", out]
        bw_home = self._bw_home(arguments)
        if bw_home:
            argv += ["--bw-home", bw_home]
        if arguments.get("workspace"):
            argv += ["--workspace",
                     self._sandboxed_path(arguments["workspace"], "workspace path")]
        if arguments.get("port") is not None:
            argv += ["--port", str(arguments["port"])]
        if arguments.get("timeout") is not None:
            argv += ["--timeout", str(arguments["timeout"])]
        if arguments.get("suiteXml"):
            argv += ["--suite-xml",
                     self._sandboxed_path(arguments["suiteXml"], "suite XML path")]
        if arguments.get("reportOut"):
            argv += ["--report-out",
                     self._sandboxed_path(arguments["reportOut"], "report path")]
        if arguments.get("dryRun"):
            argv.append("--dry-run")
        # The CLI enforces its own engine timeout; leave it room to clean up.
        timeout = max(self.timeout, int(arguments.get("timeout") or 0) + 120)
        return self._run_cli(argv, descriptor.parent, timeout=timeout)

    def _tool_files_list(self, arguments: dict) -> ToolResult:
        base = self._root()
        rel = str(arguments.get("dir") or "").strip().lstrip("/")
        directory = (base / rel).resolve() if rel else base
        if not directory.is_relative_to(base):
            return _json_result({"ok": False, "error": "path escapes the palette project directory"})
        if not directory.is_dir():
            return _json_result({"ok": False, "error": f"not a directory: {rel or '.'}"})
        files = project_tree(directory)
        prefix = directory.relative_to(base).as_posix()
        if prefix and prefix != ".":
            for item in files:
                item["path"] = f"{prefix}/{item['path']}"
        else:
            prefix = ""
        return _json_result({"ok": True, "root": str(base), "dir": prefix, "files": files})

    def _tool_file_read(self, arguments: dict) -> ToolResult:
        return _json_result(read_project_file(self._root(), arguments["path"]))

    def _tool_file_write(self, arguments: dict) -> ToolResult:
        return _json_result(write_project_file(self._root(), arguments["path"],
                                               arguments["content"]))


def serve(descriptor: str | Path = "palette.yaml", root: str | Path | None = None,
          stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Serve MCP over stdio until EOF. Nothing but protocol JSON goes to stdout."""
    server = McpServer(descriptor, root)
    source = stdin or sys.stdin
    sink = stdout or sys.stdout
    try:
        for line in source:
            # Anything a tool prints must not land in the JSON-RPC stream.
            with redirect_stdout(sys.stderr):
                response = server.handle_line(line)
            if response is None:
                continue
            sink.write(json.dumps(response, separators=(",", ":")) + "\n")
            sink.flush()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="palettekit mcp",
        description="Run the PaletteKit MCP server over stdio (JSON-RPC, newline-delimited).",
    )
    parser.add_argument("-d", "--descriptor", default="palette.yaml", help="path to palette.yaml")
    parser.add_argument("--root",
                        help="tool root for file tools (default: the descriptor's parent)")
    args = parser.parse_args(argv)
    serve(args.descriptor, args.root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
