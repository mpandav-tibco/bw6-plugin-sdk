"""JSON-RPC/MCP protocol constants, envelopes and argument validation."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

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
