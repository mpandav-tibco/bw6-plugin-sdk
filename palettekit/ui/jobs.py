"""Background job runner for the designer UI."""
from __future__ import annotations

import threading
from pathlib import Path

_JOB: dict = {"running": False, "log": "", "ok": None, "action": None}


def job_state() -> dict:
    return {"running": _JOB["running"], "log": _JOB["log"], "ok": _JOB["ok"],
            "action": _JOB["action"]}


def start_job(action: str, descriptor: Path, out: str, bw_home: str | None) -> dict:
    """Run a CLI pipeline step in the background, capturing its output."""
    if action not in ("generate", "build", "install", "test"):
        return {"ok": False, "error": f"unknown action: {action}"}
    if _JOB["running"]:
        return {"ok": False, "error": "a job is already running"}
    if action in ("build", "install") and not bw_home:
        return {"ok": False, "error": "BW home is required for build/install"}
    argv = [action, "-d", str(descriptor), "-o", out]
    if bw_home:
        argv += ["--bw-home", bw_home]

    def worker() -> None:
        from . import server
        _JOB.update(running=True, log="", ok=None, action=action)
        try:
            proc = server.spawn_cli(argv, descriptor.parent)
            assert proc.stdout is not None
            for line in proc.stdout:
                if len(_JOB["log"]) < 200_000:
                    _JOB["log"] += line
            code = proc.wait()
            _JOB.update(ok=(code == 0), log=_JOB["log"] + f"\n[exit {code}]")
        except Exception as e:  # noqa: BLE001 - job thread boundary: the failure is surfaced in the UI job log
            _JOB.update(ok=False, log=_JOB["log"] + f"\n{type(e).__name__}: {e}")
        finally:
            _JOB.update(running=False)

    threading.Thread(target=worker, daemon=True).start()
    return {"ok": True, "action": action}
