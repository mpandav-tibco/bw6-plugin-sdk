"""Unit tests for palettekit.engine_control (fake processes and HTTP, no network)."""

import http.client
import io
import queue
import tempfile
import threading
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import engine_control as ec

READY_LINE = "x TIBCO-THOR-FRWK-300006 y Started BW Application [MyApp.application:1.0] z\n"
OTHER_READY_LINE = "x TIBCO-THOR-FRWK-300006 Started BW Application [Other.application:1.0]\n"
IMPAIRED_LINE = "x TIBCO-THOR-FRWK-300019 Application [MyApp.application] is impaired\n"


class _FakeProc:
    def __init__(self, stdout, poll_result=0):
        self.stdout = stdout
        self._poll_result = poll_result

    def poll(self):
        return self._poll_result


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def _join_pump_threads() -> None:
    for thread in threading.enumerate():
        if thread.name == "palettekit-engine-log":
            thread.join(timeout=5)


class EprintTest(unittest.TestCase):
    def test_eprint_writes_to_stderr(self):
        err = io.StringIO()
        with redirect_stderr(err):
            ec.eprint("hello", "world")
        self.assertEqual(err.getvalue(), "hello world\n")


class ClassifyEngineLineTest(unittest.TestCase):
    def test_ready_without_app_filter(self):
        self.assertEqual(ec.classify_engine_line(READY_LINE), "ready")
        self.assertEqual(ec.classify_engine_line(READY_LINE, []), "ready")
        self.assertEqual(ec.classify_engine_line(READY_LINE, ["MyApp"]), "ready")

    def test_ready_for_other_app(self):
        self.assertEqual(ec.classify_engine_line(READY_LINE, ["Other"]), "started-other")

    def test_ready_token_without_ready_text_is_not_ready(self):
        self.assertIsNone(ec.classify_engine_line("TIBCO-THOR-FRWK-300006 something"))
        self.assertIsNone(ec.classify_engine_line("Started BW Application [MyApp]"))

    def test_impaired_is_case_insensitive_on_the_word(self):
        self.assertEqual(ec.classify_engine_line(IMPAIRED_LINE), "impaired")
        self.assertEqual(
            ec.classify_engine_line("TIBCO-THOR-FRWK-300019 APPLICATION IS IMPAIRED"), "impaired")

    def test_impaired_token_without_the_word_is_not_impaired(self):
        self.assertIsNone(ec.classify_engine_line("TIBCO-THOR-FRWK-300019 broken"))
        self.assertIsNone(ec.classify_engine_line("application is impaired"))

    def test_unrelated_and_empty_lines(self):
        self.assertIsNone(ec.classify_engine_line(""))
        self.assertIsNone(ec.classify_engine_line("INFO all quiet"))


class PumpOutputTest(unittest.TestCase):
    def test_lines_go_to_queue_and_log_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "engine.log"
            proc = _FakeProc(io.StringIO("one\ntwo\n"))
            lines: queue.Queue = queue.Queue()
            ec._pump_output(proc, lines, log_path)
            self.assertEqual(lines.get_nowait(), "one\n")
            self.assertEqual(lines.get_nowait(), "two\n")
            self.assertIsNone(lines.get_nowait())
            self.assertEqual(log_path.read_text(encoding="utf-8"), "one\ntwo\n")

    def test_without_log_path_lines_still_reach_the_queue(self):
        proc = _FakeProc(io.StringIO("only\n"))
        lines: queue.Queue = queue.Queue()
        ec._pump_output(proc, lines, None)
        self.assertEqual(lines.get_nowait(), "only\n")
        self.assertIsNone(lines.get_nowait())

    def test_read_failure_warns_and_still_signals_eof(self):
        def bad_stdout():
            yield "first\n"
            raise RuntimeError("pipe broke")

        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "engine.log"
            proc = _FakeProc(bad_stdout())
            lines: queue.Queue = queue.Queue()
            err = io.StringIO()
            with redirect_stderr(err):
                ec._pump_output(proc, lines, log_path)
            self.assertIn("could not read engine output: RuntimeError: pipe broke", err.getvalue())
            self.assertEqual(lines.get_nowait(), "first\n")
            self.assertIsNone(lines.get_nowait())
            self.assertEqual(log_path.read_text(encoding="utf-8"), "first\n")

    def test_missing_stdout_warns_and_signals_eof(self):
        proc = _FakeProc(None)
        lines: queue.Queue = queue.Queue()
        err = io.StringIO()
        with redirect_stderr(err):
            ec._pump_output(proc, lines, None)
        self.assertIn("could not read engine output: AssertionError", err.getvalue())
        self.assertIsNone(lines.get_nowait())


class WaitForReadyAppTest(unittest.TestCase):
    def test_ready_line_returns_ready_and_echoes_earlier_lines(self):
        proc = _FakeProc(io.StringIO("booting\n" + READY_LINE))
        out = io.StringIO()
        with redirect_stdout(out):
            result = ec.wait_for_ready_app(proc, timeout_seconds=5, app_names=["MyApp"])
        self.assertEqual(result, (True, False, READY_LINE.strip(), ""))
        self.assertIn("booting\n", out.getvalue())
        self.assertIn(READY_LINE, out.getvalue())

    def test_impaired_then_ready_reports_both(self):
        proc = _FakeProc(io.StringIO(IMPAIRED_LINE + READY_LINE))
        with redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=5, app_names=["MyApp"])
        self.assertEqual(result, (True, True, READY_LINE.strip(), IMPAIRED_LINE.strip()))

    def test_other_app_ready_does_not_finish_the_wait(self):
        proc = _FakeProc(io.StringIO(OTHER_READY_LINE + READY_LINE))
        with redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=5, app_names=["MyApp"])
        self.assertEqual(result, (True, False, READY_LINE.strip(), ""))

    def test_eof_before_ready_returns_not_ready(self):
        proc = _FakeProc(io.StringIO(OTHER_READY_LINE + "bye\n"), poll_result=3)
        with redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=5, app_names=["MyApp"])
        self.assertEqual(result, (False, False, "", ""))

    def test_impaired_then_eof_reports_impaired(self):
        proc = _FakeProc(io.StringIO(IMPAIRED_LINE))
        with redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=5)
        self.assertEqual(result, (False, True, "", IMPAIRED_LINE.strip()))

    def test_log_path_receives_the_streamed_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "engine.log"
            proc = _FakeProc(io.StringIO("booting\n" + READY_LINE))
            with redirect_stdout(io.StringIO()):
                result = ec.wait_for_ready_app(proc, timeout_seconds=5, log_path=log_path)
            self.assertTrue(result[0])
            _join_pump_threads()
            self.assertEqual(log_path.read_text(encoding="utf-8"), "booting\n" + READY_LINE)

    def test_zero_timeout_returns_immediately(self):
        proc = _FakeProc(io.StringIO(READY_LINE))
        with redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=0)
        self.assertEqual(result, (False, False, "", ""))
        _join_pump_threads()

    def test_silent_process_that_has_exited_is_detected_via_poll(self):
        proc = _FakeProc(io.StringIO(""), poll_result=0)
        with mock.patch.object(ec, "_pump_output", lambda *args: None), \
                redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=0.05)
        self.assertEqual(result, (False, False, "", ""))

    def test_silent_running_process_times_out_instead_of_hanging(self):
        proc = _FakeProc(io.StringIO(""), poll_result=None)
        with mock.patch.object(ec, "_pump_output", lambda *args: None), \
                redirect_stdout(io.StringIO()):
            result = ec.wait_for_ready_app(proc, timeout_seconds=0.05)
        self.assertEqual(result, (False, False, "", ""))


class RunOsgiCommandTest(unittest.TestCase):
    def test_success_prints_body_and_returns_zero(self):
        captured = {}

        def fake_urlopen(req, timeout=None):
            captured["url"] = req.full_url
            captured["method"] = req.get_method()
            captured["timeout"] = timeout
            return _FakeResponse(b"bundle-id 42")

        out = io.StringIO()
        with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                redirect_stdout(out):
            code, body = ec.run_osgi_command(8091, "la -a")
        self.assertEqual((code, body), (0, "bundle-id 42"))
        self.assertEqual(out.getvalue(), "bundle-id 42\n")
        self.assertEqual(captured["method"], "GET")
        self.assertEqual(captured["timeout"], 30)
        self.assertIn("http://localhost:8091/bw/framework.json/osgi?command=la%20-a", captured["url"])

    def test_success_decodes_with_errors_ignored(self):
        with mock.patch("palettekit.engine_control.urllib.request.urlopen",
                        return_value=_FakeResponse(b"\xffok\xfe")), \
                redirect_stdout(io.StringIO()):
            code, body = ec.run_osgi_command(8091, "la")
        self.assertEqual((code, body), (0, "ok"))

    def test_failures_return_one_and_report_the_exception(self):
        failures = [
            OSError("refused"),
            ValueError("bad url"),
            http.client.HTTPException("bad response"),
        ]
        for exc in failures:
            with self.subTest(exc=type(exc).__name__):
                err = io.StringIO()
                with mock.patch("palettekit.engine_control.urllib.request.urlopen", side_effect=exc), \
                        redirect_stderr(err), redirect_stdout(io.StringIO()):
                    code, body = ec.run_osgi_command(8091, "la")
                self.assertEqual(code, 1)
                self.assertEqual(body, f"{type(exc).__name__}: {exc}")
                self.assertIn(f"OSGi command 'la' failed: {type(exc).__name__}: {exc}", err.getvalue())


class FetchOsgiTest(unittest.TestCase):
    def test_success_returns_decoded_body_without_printing(self):
        captured = {}

        def fake_urlopen(url, timeout=None):
            captured["url"] = url
            captured["timeout"] = timeout
            return _FakeResponse(b"\xffstate\xfe")

        out = io.StringIO()
        with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                redirect_stdout(out):
            body = ec.fetch_osgi(8091, "la", timeout=3.5)
        self.assertEqual(body, "state")
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(captured["timeout"], 3.5)
        self.assertIn("command=la", captured["url"])

    def test_default_timeout_is_ten_seconds(self):
        captured = {}

        def fake_urlopen(url, timeout=None):
            captured["timeout"] = timeout
            return _FakeResponse(b"x")

        with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen):
            ec.fetch_osgi(8091, "la")
        self.assertEqual(captured["timeout"], 10)

    def test_any_failure_returns_none_quietly(self):
        failures = [
            OSError("refused"),
            ValueError("bad url"),
            http.client.HTTPException("bad response"),
            urllib.error.URLError("no route"),
        ]
        for exc in failures:
            with self.subTest(exc=type(exc).__name__):
                err = io.StringIO()
                with mock.patch("palettekit.engine_control.urllib.request.urlopen", side_effect=exc), \
                        redirect_stderr(err):
                    self.assertIsNone(ec.fetch_osgi(8091, "la"))
                self.assertEqual(err.getvalue(), "")


class SummarizeApplicationsTest(unittest.TestCase):
    def test_name_state_and_detail(self):
        output = "Name : AppOne\nState : Running\n  started in 3s \nName : AppTwo\nState : Deploying\n"
        self.assertEqual(ec.summarize_applications(output),
                         ["AppOne: Running (started in 3s)", "AppTwo: Deploying"])

    def test_detail_line_with_a_colon_is_treated_as_another_field(self):
        output = "Name : App\nState : Running\nConfigState : InSync\n"
        self.assertEqual(ec.summarize_applications(output), ["App: Running"])

    def test_state_without_a_name_is_ignored(self):
        self.assertEqual(ec.summarize_applications("State : Running\n"), [])
        self.assertEqual(ec.summarize_applications("Name : \nState : Running\n"), [])

    def test_new_name_resets_state_and_second_state_is_ignored(self):
        output = ("Name : First\nState : Running\nState : Stopped\n"
                  "Name : Second\nState : Queued\n")
        self.assertEqual(ec.summarize_applications(output), ["First: Running", "Second: Queued"])

    def test_name_without_state_produces_no_line(self):
        self.assertEqual(ec.summarize_applications("Name : Lonely\nBundle : x [1]\n"), [])

    def test_empty_and_unrelated_output(self):
        self.assertEqual(ec.summarize_applications(""), [])
        self.assertEqual(ec.summarize_applications("Applications:\n----\n"), [])


class RunTestsViaRestTest(unittest.TestCase):
    def make_suite(self, tmp: str) -> Path:
        suite = Path(tmp) / "suite.xml"
        suite.write_bytes(b"<suite>\x00\xff</suite>")
        return suite

    def test_no_suite_file_skips_runtest_after_enabling_debug(self):
        calls = []

        def fake_urlopen(url, timeout=None):
            calls.append((url, timeout))
            return _FakeResponse(b"debug on")

        out = io.StringIO()
        with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                redirect_stdout(out):
            result = ec.run_tests_via_rest(8091, None)
        self.assertEqual(result, (0, None))
        self.assertEqual(calls, [("http://localhost:8091/bwut/tests/enabledebug", 30)])
        self.assertIn("skipping /tests/runtest", out.getvalue())

    def test_enabledebug_failure_is_reported_but_does_not_abort(self):
        err = io.StringIO()
        with mock.patch("palettekit.engine_control.urllib.request.urlopen",
                        side_effect=OSError("refused")), \
                redirect_stderr(err), redirect_stdout(io.StringIO()):
            result = ec.run_tests_via_rest(8091, None)
        self.assertEqual(result, (0, None))
        self.assertIn("enabledebug failed: OSError: refused", err.getvalue())

    def test_suite_is_posted_and_its_result_returned(self):
        with tempfile.TemporaryDirectory() as tmp:
            suite = self.make_suite(tmp)
            captured = []

            def fake_urlopen(req, timeout=None):
                url = req if isinstance(req, str) else req.full_url
                captured.append((url, timeout, req))
                return _FakeResponse(b"tests passed")

            with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen):
                result = ec.run_tests_via_rest(8091, str(suite))
            self.assertEqual(result, (0, "tests passed"))
            self.assertEqual(captured[0][0], "http://localhost:8091/bwut/tests/enabledebug")
            self.assertEqual(captured[0][1], 30)
            self.assertEqual(captured[1][0], "http://localhost:8091/bwut/tests/runtest")
            self.assertEqual(captured[1][1], 300)
            request = captured[1][2]
            self.assertEqual(request.get_method(), "POST")
            self.assertEqual(request.data, suite.read_bytes())
            self.assertEqual(request.get_header("Content-type"), "application/xml")

    def test_enabledebug_failure_still_posts_the_suite(self):
        with tempfile.TemporaryDirectory() as tmp:
            suite = self.make_suite(tmp)
            calls = {"n": 0}

            def fake_urlopen(req, timeout=None):
                calls["n"] += 1
                if calls["n"] == 1:
                    raise OSError("debug endpoint down")
                return _FakeResponse(b"ran")

            err = io.StringIO()
            with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                    redirect_stderr(err):
                result = ec.run_tests_via_rest(8091, str(suite))
            self.assertEqual(result, (0, "ran"))
            self.assertIn("enabledebug failed", err.getvalue())

    def test_http_error_from_runtest_returns_code_2_and_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            suite = self.make_suite(tmp)
            calls = {"n": 0}

            def fake_urlopen(req, timeout=None):
                calls["n"] += 1
                if calls["n"] == 1:
                    return _FakeResponse(b"ok")
                raise urllib.error.HTTPError("http://localhost:8091/bwut/tests/runtest", 503,
                                             "unavailable", hdrs=None,
                                             fp=io.BytesIO(b"suite exploded"))

            err = io.StringIO()
            with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                    redirect_stderr(err):
                result = ec.run_tests_via_rest(8091, str(suite))
            self.assertEqual(result, (2, "suite exploded"))
            self.assertIn("runtest failed: HTTP 503: suite exploded", err.getvalue())

    def test_network_error_from_runtest_returns_code_2_and_exception_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            suite = self.make_suite(tmp)
            calls = {"n": 0}

            def fake_urlopen(req, timeout=None):
                calls["n"] += 1
                if calls["n"] == 1:
                    return _FakeResponse(b"ok")
                raise OSError("connection reset")

            err = io.StringIO()
            with mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                    redirect_stderr(err):
                result = ec.run_tests_via_rest(8091, str(suite))
            self.assertEqual(result, (2, "OSError: connection reset"))
            self.assertIn("runtest failed: OSError: connection reset", err.getvalue())

    def test_missing_suite_file_raises_before_any_runtest_call(self):
        calls = []

        def fake_urlopen(url, timeout=None):
            calls.append(url)
            return _FakeResponse(b"ok")

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("palettekit.engine_control.urllib.request.urlopen", fake_urlopen), \
                redirect_stdout(io.StringIO()), self.assertRaises(FileNotFoundError):
            ec.run_tests_via_rest(8091, str(Path(tmp) / "missing.xml"))
        self.assertEqual(calls, ["http://localhost:8091/bwut/tests/enabledebug"])


if __name__ == "__main__":
    unittest.main()
