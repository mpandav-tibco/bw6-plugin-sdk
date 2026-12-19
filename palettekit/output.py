"""User-facing output seam.

Library code never calls ``print`` directly: it goes through this module so
callers, tests and embedders can capture or redirect output.  The streams are
looked up at call time (inside the methods), so ``contextlib.redirect_stdout``
and friends keep working.
"""

from __future__ import annotations

import sys

PREFIX = "[palettekit] "


class Output:
    """Default output sink: informational text to stdout, errors to stderr."""

    def info(self, message: str) -> None:
        print(f"{PREFIX}{message}")

    def plain(self, message: str = "", *, end: str = "\n") -> None:
        print(message, end=end)

    def err(self, message: str) -> None:
        print(message, file=sys.stderr)


_output: Output | None = None


def get_output() -> Output:
    global _output
    if _output is None:
        _output = Output()
    return _output


def set_output(output: Output | None) -> None:
    global _output
    _output = output


def info(message: str) -> None:
    get_output().info(message)


def plain(message: str = "", *, end: str = "\n") -> None:
    get_output().plain(message, end=end)


def err(message: str) -> None:
    get_output().err(message)
