"""MCP request dispatcher, lifecycle and tool implementations."""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

import yaml

from .. import __version__, output
from ..descriptor import load
from ..descriptor_schema import descriptor_schema, semantic_errors
from ..plan import format_plan
from ..ui.server import (
    MAX_DESCRIPTOR_BYTES,
    descriptor_state,  # public shared API: YAML + model + validation state
    preview_structure,
    project_tree,
    read_descriptor_text,
    read_project_file,
    validate_text,
    write_project_file,
)
from .protocol import (
    _GATED_METHODS,
    _REQUEST_METHODS,
    DEFAULT_PROTOCOL_VERSION,
    MAX_OUTPUT,
    NOT_INITIALIZED,
    SERVER_NAME,
    SUPPORTED_PROTOCOL_VERSIONS,
    RpcError,
    ToolResult,
    _decode_line,
    _envelope_error,
    _error_response,
    _json_result,
    _jsonable,
    _tool_timeout,
    _validate_arguments,
)
from .tools import TOOLS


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
            # Resolve through the package facade so tests can patch
            # ``palettekit.mcp_server.run_cli_process``.
            from palettekit import mcp_server
            result = mcp_server.run_cli_process(argv, cwd, limit, cancel=self._cancel)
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
