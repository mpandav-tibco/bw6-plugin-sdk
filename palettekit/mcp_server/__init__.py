"""Model Context Protocol (MCP) server for PaletteKit.

``palettekit mcp`` speaks JSON-RPC 2.0 over stdio using MCP's stdio framing
(newline-delimited JSON, not the LSP ``Content-Length`` framing), so AI
clients can read/write/validate descriptors, preview the designer structure,
plan, generate, build, install, test and manage project files.

Standard library only. Requests follow the MCP lifecycle (``initialize`` must
come first and only once); tool calls run on a worker thread so a running
command can be cancelled, and all responses are written by the main thread in
request order. JSON-RPC batches are rejected: MCP 2025-06-18 removed batching.

The implementation is split by concern: ``protocol`` (constants, envelopes,
validation), ``tools`` (tool schemas), ``server`` (the dispatcher and tool
handlers), ``transport`` (stdio worker loop and cancellation) and
``entrypoint`` (``palettekit mcp`` CLI).
"""
from __future__ import annotations

import argparse as argparse
import json as json
import os as os
import queue as queue
import sys as sys
import threading as threading
from collections.abc import Callable as Callable
from contextlib import redirect_stdout as redirect_stdout
from dataclasses import asdict as asdict
from dataclasses import dataclass as dataclass
from pathlib import Path as Path
from typing import Any as Any
from typing import TextIO as TextIO
from typing import cast as cast

import yaml as yaml

from .. import __version__ as __version__
from .. import output as output
from ..cli_process import run_cli_process as run_cli_process
from ..descriptor import load as load
from ..descriptor_schema import descriptor_schema as descriptor_schema
from ..descriptor_schema import semantic_errors as semantic_errors
from ..plan import format_plan as format_plan
from ..ui.server import MAX_DESCRIPTOR_BYTES as MAX_DESCRIPTOR_BYTES
from ..ui.server import descriptor_state as descriptor_state
from ..ui.server import preview_structure as preview_structure
from ..ui.server import project_tree as project_tree
from ..ui.server import read_descriptor_text as read_descriptor_text
from ..ui.server import read_project_file as read_project_file
from ..ui.server import validate_text as validate_text
from ..ui.server import write_project_file as write_project_file
from .entrypoint import main as main
from .protocol import _GATED_METHODS as _GATED_METHODS
from .protocol import _REQUEST_METHODS as _REQUEST_METHODS
from .protocol import _TYPE_CHECKS as _TYPE_CHECKS
from .protocol import DEFAULT_PROTOCOL_VERSION as DEFAULT_PROTOCOL_VERSION
from .protocol import DEFAULT_TOOL_TIMEOUT as DEFAULT_TOOL_TIMEOUT
from .protocol import MAX_OUTPUT as MAX_OUTPUT
from .protocol import NOT_INITIALIZED as NOT_INITIALIZED
from .protocol import SERVER_NAME as SERVER_NAME
from .protocol import SUPPORTED_PROTOCOL_VERSIONS as SUPPORTED_PROTOCOL_VERSIONS
from .protocol import RpcError as RpcError
from .protocol import ToolResult as ToolResult
from .protocol import _decode_line as _decode_line
from .protocol import _envelope_error as _envelope_error
from .protocol import _error_response as _error_response
from .protocol import _json_result as _json_result
from .protocol import _jsonable as _jsonable
from .protocol import _tool_timeout as _tool_timeout
from .protocol import _valid_id as _valid_id
from .protocol import _validate_arguments as _validate_arguments
from .server import McpServer as McpServer
from .tools import _BW_ARG as _BW_ARG
from .tools import _OUT_ARG as _OUT_ARG
from .tools import _PATH_ARG as _PATH_ARG
from .tools import TOOLS as TOOLS
from .tools import _tool as _tool
from .transport import _handle_notification as _handle_notification
from .transport import _handle_request as _handle_request
from .transport import _pump_events as _pump_events
from .transport import _reader_loop as _reader_loop
from .transport import _route_message as _route_message
from .transport import _silence_stdout as _silence_stdout
from .transport import _worker_loop as _worker_loop
from .transport import _write_response as _write_response
from .transport import serve as serve
