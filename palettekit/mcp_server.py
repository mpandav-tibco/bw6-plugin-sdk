"""Model Context Protocol (MCP) server for PaletteKit.

``palettekit mcp`` speaks JSON-RPC 2.0 over stdio using MCP's stdio framing
(newline-delimited JSON, not the LSP ``Content-Length`` framing), so AI
clients can read/write/validate descriptors, preview the designer structure,
plan, generate, build, install, test and manage project files.

Standard library only. Requests follow the MCP lifecycle (``initialize`` must
come first and only once); tool calls run on a worker thread so a running
command can be cancelled, and all responses are written by the main thread in
request order. JSON-RPC batches are rejected: MCP 2025-06-18 removed batching.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
from collections.abc import Callable
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TextIO, cast

import yaml

from . import __version__, output
from .cli_process import run_cli_process
from .descriptor import load
from .descriptor_schema import descriptor_schema, semantic_errors
from .plan import format_plan
from .ui.server import (
    MAX_DESCRIPTOR_BYTES,
    descriptor_state,  # public shared API: YAML + model + validation state
    preview_structure,
    project_tree,
    read_descriptor_text,
    read_project_file,
    validate_text,
    write_project_file,
)

SERVER_NAME = "palettekit"
SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[-1]
MAX_OUTPUT = 200_000
DEFAULT_TOOL_TIMEOUT = 3600
# JSON-RPC error code MCP uses for requests received before initialize.
NOT_INITIALIZED = -32002
# Methods a client invokes with an id; a notification carrying one of these
# names has its (missing) work skipped rather than executed.
_REQUEST_METHODS = frozenset({"initialize", "ping", "tools/list", "tools/call"})
# Methods that require a completed initialize handshake first.
_GATED_METHODS = frozenset({"tools/list", "tools/call"})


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


def _decode_line(line: str) -> tuple[dict | None, dict | None]:
    """Return ``(message, error_response)`` for one newline-delimited JSON line.

    Batches are rejected consistently with MCP 2025-06-18, which removed
    JSON-RPC batching, instead of being silently half-supported.
    """
    text = line.strip()
    if not text:
        return None, None
    try:
        message = json.loads(text)
    except json.JSONDecodeError as e:
        return None, _error_response(None, -32700, f"Parse error: {e}")
    if isinstance(message, list):
        return None, _error_response(
            None, -32600, "Invalid Request: batch requests are not supported")
    if not isinstance(message, dict):
        return None, _error_response(
            None, -32600, "Invalid Request: expected a JSON object")
    return message, None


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


def _envelope_error(message: dict) -> dict | None:
    """Validate the JSON-RPC envelope of ``message``; return an error response
    to send back, or None when the envelope is usable."""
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
    return None


_PATH_ARG = {
    "type": "string",
    "description": "Descriptor path, absolute or relative to the palette project directory. "
                   "Defaults to the descriptor the server was started with (palette.yaml). "
                   "Must resolve inside the project directory.",
}
_OUT_ARG = {"type": "string", "description": "Output directory for generated/build artifacts."}
_BW_ARG = {
    "type": "string",
    "description": "BW6 installation directory. Falls back to the BW_HOME environment "
                   "variable. Intentionally not sandboxed: the installation lives outside "
                   "the palette project.",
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
        self._lifecycle_lock = threading.Lock()
        self._initialize_received = False
        self._cancel: threading.Event | None = None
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
        self._methods: dict[str, Callable[[Any, threading.Event | None], dict | None]] = {
            "initialize": self._handle_initialize,
            "ping": self._handle_ping,
            "tools/list": self._handle_tools_list,
            "tools/call": self._handle_tools_call,
            "notifications/initialized": self._handle_notification,
            "notifications/cancelled": self._handle_notification,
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
        """Resolve the BW6 installation directory.

        ``bwHome`` is deliberately *not* sandboxed: it names the BusinessWorks
        installation (with its Maven and engine binaries), which lives outside
        the palette project by definition. It is only used to build a command
        line, never to read or write project files on the client's behalf.
        """
        value = arguments.get("bwHome") or os.environ.get("BW_HOME")
        return str(Path(value).expanduser()) if value else None

    # -- validation ------------------------------------------------------

    @staticmethod
    def _check_yaml(text: str) -> tuple[bool, str]:
        """Parse YAML with the real descriptor parser, then check the JSON Schema."""
        size = len(text.encode("utf-8"))
        if size > MAX_DESCRIPTOR_BYTES:
            return False, (f"descriptor is too large: {size} bytes "
                           f"(limit {MAX_DESCRIPTOR_BYTES})")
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

    # -- lifecycle -------------------------------------------------------

    def _begin_initialize(self) -> None:
        with self._lifecycle_lock:
            if self._initialize_received:
                raise RpcError(-32600, "Invalid Request: 'initialize' was already received")
            self._initialize_received = True

    def _is_initialized(self) -> bool:
        with self._lifecycle_lock:
            return self._initialize_received

    def _tools_call(self, params, cancel: threading.Event | None = None) -> dict:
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
        previous = self._cancel
        self._cancel = cancel
        try:
            result = handler(arguments)
        except RpcError:
            raise
        except Exception as e:  # noqa: BLE001 - tool-call boundary: reported inside the tool result
            result = ToolResult(f"error: {type(e).__name__}: {e}", True)
        finally:
            self._cancel = previous
        return result.as_content()

    # -- method handlers (the dispatch table entries) ---------------------

    def _handle_initialize(self, params: Any, cancel: threading.Event | None) -> dict:
        self._begin_initialize()
        return self._initialize(params)

    @staticmethod
    def _handle_ping(params: Any, cancel: threading.Event | None) -> dict:
        return {}

    @staticmethod
    def _handle_tools_list(params: Any, cancel: threading.Event | None) -> dict:
        return {"tools": TOOLS}

    def _handle_tools_call(self, params: Any, cancel: threading.Event | None) -> dict:
        return self._tools_call(params, cancel)

    @staticmethod
    def _handle_notification(params: Any, cancel: threading.Event | None) -> None:
        return None

    def _require_initialized(self) -> None:
        if not self._is_initialized():
            raise RpcError(NOT_INITIALIZED,
                           "Server not initialized: send 'initialize' first")

    def _dispatch(self, method: str, params: Any, cancel: threading.Event | None,
                  notification: bool, request_id: Any) -> dict | None:
        """Route a validated method to its handler and build the response
        (None for notifications and unknown notifications)."""
        handler = self._methods.get(method)
        if handler is None:
            self._require_initialized()
            if notification:
                return None
            return _error_response(request_id, -32601, f"Method not found: {method}")
        if method in _GATED_METHODS:
            self._require_initialized()
        result = handler(params, cancel)
        if result is None:
            return None
        return {"jsonrpc": "2.0", "id": request_id, "result": result}

    def handle(self, message: Any, cancel: threading.Event | None = None) -> dict | None:
        """Dispatch one JSON-RPC message. Returns None for notifications.

        ``cancel`` is set by the transport when the client sends
        ``notifications/cancelled`` for this request; running CLI commands
        poll it and kill their process group when it fires.
        """
        if not isinstance(message, dict):
            return _error_response(None, -32600, "Invalid Request: expected a JSON object")
        envelope_error = _envelope_error(message)
        if envelope_error is not None:
            return envelope_error
        request_id = message.get("id")
        method = cast(str, message.get("method"))
        notification = "id" not in message
        if notification and method in _REQUEST_METHODS:
            # Requests must carry an id; never execute work for a notification.
            return None
        params = message.get("params", {})
        try:
            response = self._dispatch(method, params, cancel, notification, request_id)
        except RpcError as e:
            if notification:
                return None
            return _error_response(request_id, e.code, e.message)
        except Exception as e:  # noqa: BLE001 - stdio dispatch boundary: answer requests, log notifications, never crash the loop
            if notification:
                output.err(f"[palettekit] warning: could not handle notification {method}: "
                           f"{type(e).__name__}: {e}")
                return None
            return _error_response(request_id, -32603, f"Internal error: {type(e).__name__}: {e}")
        if notification:
            return None
        return response

    def handle_line(self, line: str):
        """Parse and dispatch one newline-delimited JSON message (no batches)."""
        message, error = _decode_line(line)
        if error is not None:
            return error
        if message is None:
            return None
        return self.handle(message)

    # -- tool implementations -------------------------------------------

    def _tool_descriptor_read(self, arguments: dict) -> ToolResult:
        path = self._descriptor_path(arguments.get("path"))
        if not path.is_file():
            return _json_result({"ok": False, "path": str(path),
                                 "error": "descriptor not found"})
        state = descriptor_state(path, remember=False)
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
        try:
            text = read_descriptor_text(path)
        except ValueError as e:
            return _json_result({"ok": False, "path": str(path), "error": str(e)})
        ok, error = self._check_yaml(text)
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
        except Exception as e:  # noqa: BLE001 - tool boundary: descriptor load failures are surfaced to the client
            return ToolResult(f"error: {type(e).__name__}: {e}", True)
        return ToolResult(format_plan(descriptor), False)

    def _tool_preview(self, arguments: dict) -> ToolResult:
        path = self._descriptor_path(arguments.get("path"))
        if not path.is_file():
            return _json_result({"ok": False, "path": str(path),
                                 "error": "descriptor not found"})
        state = descriptor_state(path, remember=False)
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
        limit = timeout or self.timeout
        try:
            result = run_cli_process(argv, cwd, limit, cancel=self._cancel)
        except OSError as e:
            return ToolResult(f"error: {e}", True)
        output = result.output
        if len(output) > MAX_OUTPUT:
            half = MAX_OUTPUT // 2
            output = output[:half] + "\n... [output truncated] ...\n" + output[-half:]
        payload = {
            "ok": result.exit_code == 0 and not result.timed_out and not result.cancelled,
            "command": " ".join(argv),
            "output": output,
        }
        if result.exit_code is not None:
            payload["exitCode"] = result.exit_code
        if result.timed_out:
            payload["error"] = f"command timed out after {limit}s"
        if result.cancelled:
            payload["cancelled"] = True
            payload["error"] = "command cancelled"
        return _json_result(payload)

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


def _write_response(sink: TextIO, response: dict) -> None:
    sink.write(json.dumps(response, separators=(",", ":")) + "\n")
    sink.flush()


def _silence_stdout() -> None:
    """Point stdout at devnull after a broken pipe so the interpreter's final
    flush cannot raise BrokenPipeError again on shutdown."""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError, AttributeError):
        pass


def _reader_loop(source: TextIO, events: queue.Queue) -> None:
    """Read input lines into the event queue until EOF or a broken pipe."""
    try:
        for line in source:
            events.put(("line", line))
    except (BrokenPipeError, OSError):
        pass
    finally:
        events.put(("eof", None))


def _handle_notification(server: McpServer, message: dict,
                         events: queue.Queue) -> None:
    """Handle one notification on the worker, logging any failure."""
    method = message.get("method")
    try:
        with redirect_stdout(sys.stderr):
            response = server.handle(message)
    except Exception as exc:  # noqa: BLE001 - notification worker boundary: log to stderr and continue; notifications never answer
        output.err(f"[palettekit] warning: could not handle notification {method}: "
                   f"{type(exc).__name__}: {exc}")
        return
    # A malformed "notification" (e.g. {}) still deserves the
    # JSON-RPC error response with a null id; real notifications
    # return None.
    if response is not None:
        events.put(("response", response))


def _handle_request(server: McpServer, request_id: Any, message: dict,
                    events: queue.Queue, cancel: threading.Event,
                    stopping: threading.Event, state_lock: threading.Lock,
                    active: dict[str, Any], pending: list,
                    cancelled: list) -> None:
    """Run one request on the worker and queue its response."""
    method = message.get("method")
    with state_lock:
        active.update(id=request_id, method=method)
        cancel.clear()
        while request_id in pending:
            pending.remove(request_id)
        skip = stopping.is_set() or request_id in cancelled
        while request_id in cancelled:
            cancelled.remove(request_id)
    if skip:
        with state_lock:
            active.update(id=None, method=None)
        return
    token = None if method == "initialize" else cancel
    try:
        with redirect_stdout(sys.stderr):
            response = server.handle(message, cancel=token)
    except Exception as e:  # noqa: BLE001 - stdio worker boundary: turn failures into a JSON-RPC error response
        response = _error_response(request_id, -32603, f"Internal error: {type(e).__name__}: {e}")
    with state_lock:
        active.update(id=None, method=None)
        was_cancelled = request_id in cancelled or (
            token is not None and cancel.is_set())
        while request_id in cancelled:
            cancelled.remove(request_id)
    if response is not None and not was_cancelled:
        events.put(("response", response))


def _worker_loop(server: McpServer, work: queue.Queue, events: queue.Queue,
                 cancel: threading.Event, stopping: threading.Event,
                 state_lock: threading.Lock, active: dict[str, Any],
                 pending: list, cancelled: list) -> None:
    """Consume queued messages on the worker thread until stopped."""
    try:
        while True:
            item = work.get()
            if item is None:
                break
            kind, request_id, message = item
            if kind == "notification":
                _handle_notification(server, message, events)
                continue
            _handle_request(server, request_id, message, events, cancel,
                            stopping, state_lock, active, pending, cancelled)
    finally:
        events.put(("stopped", None))


def _pump_events(events: queue.Queue, sink: TextIO, work: queue.Queue,
                 active: dict, pending: list, cancelled: list,
                 cancel: threading.Event, state_lock: threading.Lock) -> bool:
    """Run the main event loop; return True when the wire broke or was interrupted."""
    broken = False
    try:
        while True:
            kind, value = events.get()
            if kind == "line":
                message, error = _decode_line(value)
                if error is not None:
                    _write_response(sink, error)
                elif message is not None:
                    _route_message(message, work, active, pending, cancelled,
                                   cancel, state_lock)
            elif kind == "response":
                _write_response(sink, value)
            elif kind == "eof":
                work.put(None)
            elif kind == "stopped":
                break
    except BrokenPipeError:
        broken = True
        if sink is sys.stdout:
            _silence_stdout()
    except KeyboardInterrupt:
        broken = True
    return broken


def serve(descriptor: str | Path = "palette.yaml", root: str | Path | None = None,
          stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
    """Serve MCP over stdio until EOF. Nothing but protocol JSON goes to stdout.

    All messages are dispatched by one worker thread while this thread keeps
    reading input, so ``notifications/cancelled`` can stop a running tool (the
    worker kills the CLI process group) without the two threads ever racing on
    ``sys.stdout`` redirection. The worker is the only producer of responses,
    which keeps stdout ordered by request. Requests (including ping) queue
    behind a running tool call; cancellation is the one message handled
    immediately.
    """
    server = McpServer(descriptor, root)
    source = stdin or sys.stdin
    sink = stdout or sys.stdout

    events: queue.Queue = queue.Queue()
    work: queue.Queue = queue.Queue()
    cancel = threading.Event()
    stopping = threading.Event()
    state_lock = threading.Lock()
    active: dict[str, Any] = {"id": None, "method": None}
    pending: list = []
    cancelled: list = []

    reader_thread = threading.Thread(target=_reader_loop, args=(source, events),
                                     name="mcp-stdin", daemon=True)
    worker_thread = threading.Thread(
        target=_worker_loop,
        args=(server, work, events, cancel, stopping, state_lock,
              active, pending, cancelled),
        name="mcp-worker", daemon=True)
    reader_thread.start()
    worker_thread.start()

    broken = False
    try:
        broken = _pump_events(events, sink, work, active, pending, cancelled,
                              cancel, state_lock)
    finally:
        stopping.set()
        with state_lock:
            cancel.set()
        work.put(None)
        worker_thread.join(timeout=5 if broken else 10)


def _route_message(message: dict, work: queue.Queue, active: dict, pending: list,
                   cancelled: list, cancel: threading.Event,
                   state_lock: threading.Lock) -> None:
    """Queue a decoded message, or record a cancellation for the worker."""
    method = message.get("method")
    if method == "notifications/cancelled":
        params = message.get("params")
        request_id = params.get("requestId") if isinstance(params, dict) else None
        with state_lock:
            if active["id"] == request_id and active["method"] != "initialize":
                cancel.set()
            elif request_id in pending:
                cancelled.append(request_id)
        return
    request_id = message.get("id")
    if "id" not in message:
        work.put(("notification", None, message))
        return
    with state_lock:
        pending.append(request_id)
    work.put(("request", request_id, message))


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
