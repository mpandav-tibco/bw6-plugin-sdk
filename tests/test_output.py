"""Tests for the output seam the library uses instead of calling print()."""

from __future__ import annotations

import contextlib
import io
import unittest

from palettekit import output


class _RecordingOutput:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def info(self, message: str) -> None:
        self.calls.append(("info", message))

    def plain(self, message: str = "", *, end: str = "\n") -> None:
        self.calls.append(("plain", message))

    def err(self, message: str) -> None:
        self.calls.append(("err", message))


class OutputTest(unittest.TestCase):
    def tearDown(self) -> None:
        output.set_output(None)

    def test_info_writes_prefixed_message_to_stdout(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            output.info("hello")
        self.assertEqual(out.getvalue(), "[palettekit] hello\n")
        self.assertEqual(err.getvalue(), "")

    def test_plain_writes_message_without_prefix(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            output.plain("hello")
            output.plain()
        self.assertEqual(out.getvalue(), "hello\n\n")

    def test_plain_honors_end(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            output.plain("no newline", end="")
        self.assertEqual(out.getvalue(), "no newline")

    def test_err_writes_to_stderr(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            output.err("boom")
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue(), "boom\n")

    def test_set_output_swaps_the_sink_and_none_restores_it(self) -> None:
        fake = _RecordingOutput()
        output.set_output(fake)
        output.info("i")
        output.plain("p")
        output.err("e")
        self.assertEqual(fake.calls, [("info", "i"), ("plain", "p"), ("err", "e")])

        output.set_output(None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            output.info("back")
        self.assertEqual(out.getvalue(), "[palettekit] back\n")


if __name__ == "__main__":
    unittest.main()
