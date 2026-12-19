"""Stdio transport, worker loop, cancellation and JSON-RPC response routing."""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, TextIO

from .. import output
from .protocol import _decode_line, _error_response
from .server import McpServer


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
    # Resolve through the package facade so tests can patch
    # ``palettekit.mcp_server.McpServer``.
    from palettekit import mcp_server
    server = mcp_server.McpServer(descriptor, root)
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
