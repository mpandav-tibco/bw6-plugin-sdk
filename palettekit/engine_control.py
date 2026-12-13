"""Process control helpers for the headless BW engine."""

from __future__ import annotations

import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

READY_TOKEN = "TIBCO-THOR-FRWK-300006"
READY_TEXT = "Started BW Application"
IMPAIRED_TOKEN = "TIBCO-THOR-FRWK-300019"


def eprint(*a):
    print(*a, file=sys.stderr)

def wait_for_ready(proc: subprocess.Popen, timeout_minutes: float):
    deadline = time.time() + timeout_minutes * 60
    ready = False
    impaired = False
    # stream output live, mirroring EngineRunner
    assert proc.stdout is not None
    while True:
        line = proc.stdout.readline()
        if line:
            sys.stdout.write(line)
            sys.stdout.flush()
            if READY_TOKEN in line and READY_TEXT in line:
                ready = True
                return ready, impaired
            if IMPAIRED_TOKEN in line and "impaired" in line.lower():
                impaired = True
        else:
            # no line; check if process exited
            if proc.poll() is not None:
                return ready, impaired
            if time.time() > deadline:
                return ready, impaired
            time.sleep(0.1)

def run_osgi_command(port: int, command: str):
    url = f"http://localhost:{port}/bw/framework.json/osgi?command={urllib.parse.quote(command)}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            print(body)
            return 0, body
    except Exception as e:
        eprint(f"OSGi command '{command}' failed: {e}")
        return 1, str(e)

def run_tests_via_rest(port: int, suite_file: str | None):
    base = f"http://localhost:{port}/bwut"
    # enable debug (like BWTestRunner)
    try:
        urllib.request.urlopen(base + "/tests/enabledebug", timeout=30).read()
    except Exception as e:
        eprint(f"enabledebug failed: {e}")

    if not suite_file:
        print("No --suite-xml provided; skipping /tests/runtest call (engine is up).")
        return 0, None
    payload = Path(suite_file).read_bytes()
    req = urllib.request.Request(base + "/tests/runtest", data=payload,
                                 headers={"Content-Type": "application/xml"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = resp.read().decode("utf-8", errors="ignore")
            return 0, body
    except Exception as e:
        eprint(f"runtest failed: {e}")
        return 2, str(e)

