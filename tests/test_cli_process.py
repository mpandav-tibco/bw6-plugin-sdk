import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from palettekit.cli_process import (
    cli_command,
    cli_environment,
    run_cli_process,
    terminate_process_group,
)


def _process_alive(pid: int) -> bool:
    if os.name == "nt":  # os.kill(pid, 0) is not a liveness probe on Windows
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                             capture_output=True, text=True, check=False).stdout
        return str(pid) in out.split()
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    if os.name != "posix":
        return True
    # A zombie still answers signal 0; treat it as gone.
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)],
                         capture_output=True, text=True, check=False).stdout.strip()
    return bool(out) and not out.startswith("Z")


class CliProcessTest(unittest.TestCase):
    def test_cli_command_runs_the_cli_main(self):
        command = cli_command(["plan", "-d", "palette.yaml"])
        self.assertEqual(command[0], sys.executable)
        self.assertEqual(command[1], "-c")
        self.assertIn("from palettekit.cli import main", command[2])
        self.assertEqual(command[3:], ["plan", "-d", "palette.yaml"])

    def test_cli_environment_prepends_the_package_root(self):
        with mock.patch.dict(os.environ, {"PYTHONPATH": "/already/there"}, clear=False):
            env = cli_environment()
        root = str(Path(__file__).resolve().parents[1])
        self.assertEqual(env["PYTHONPATH"], root + os.pathsep + "/already/there")

    def test_cli_environment_without_existing_pythonpath(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            env = cli_environment()
        self.assertEqual(env["PYTHONPATH"], str(Path(__file__).resolve().parents[1]))

    def test_run_captures_output_and_exit_code(self):
        with tempfile.TemporaryDirectory() as td:
            result = run_cli_process(["--help"], td, timeout=60)
        self.assertEqual(result.exit_code, 0)
        self.assertIn("usage: palettekit", result.output)
        self.assertFalse(result.timed_out)
        self.assertFalse(result.cancelled)

    def test_timeout_kills_the_process_group(self):
        with mock.patch("palettekit.cli_process.cli_command",
                        return_value=[sys.executable, "-c", "import time; time.sleep(60)"]), \
                mock.patch("palettekit.cli_process.terminate_process_group",
                           wraps=terminate_process_group) as killer:
            result = run_cli_process([], tempfile.gettempdir(), timeout=0.5)
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.exit_code)
        killer.assert_called_once()

    def test_cancel_kills_the_process(self):
        cancel = threading.Event()
        threading.Timer(0.3, cancel.set).start()
        started = time.monotonic()
        with mock.patch("palettekit.cli_process.cli_command",
                        return_value=[sys.executable, "-c", "import time; time.sleep(60)"]):
            result = run_cli_process([], tempfile.gettempdir(), timeout=30, cancel=cancel)
        self.assertTrue(result.cancelled)
        self.assertLess(time.monotonic() - started, 10)

    def test_terminate_process_group_kills_grandchildren(self):
        with tempfile.TemporaryDirectory() as td:
            pid_file = Path(td) / "grandchild.pid"
            script = (
                "import subprocess, sys, time\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(120)'])\n"
                f"with open({str(pid_file)!r}, 'w') as f:\n"
                "    f.write(str(child.pid))\n"
                "time.sleep(120)\n"
            )
            proc = subprocess.Popen([sys.executable, "-c", script],
                                    start_new_session=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                deadline = time.time() + 10
                while not pid_file.exists() and time.time() < deadline:
                    time.sleep(0.02)
                self.assertTrue(pid_file.exists(), "grandchild never started")
                grandchild = int(pid_file.read_text())
                terminate_process_group(proc)
                proc.wait(timeout=10)
                deadline = time.time() + 10
                while _process_alive(grandchild) and time.time() < deadline:
                    time.sleep(0.05)
                self.assertFalse(_process_alive(grandchild),
                                 "grandchild survived the process-group kill")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()


if __name__ == "__main__":
    unittest.main()
