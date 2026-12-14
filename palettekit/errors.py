"""Typed errors for PaletteKit."""

from __future__ import annotations


class PaletteKitError(Exception):
    """Base class for PaletteKit failures."""


class EngineError(PaletteKitError):
    """Base class for headless-engine failures."""


class EngineConfigurationError(EngineError):
    """The engine cannot be configured (missing paths, sources, JRE...)."""


class EngineStartError(EngineError):
    """The engine started but the application did not reach the ready state."""


class EngineTestError(EngineError):
    """The engine started but a test suite failed."""


class BuildError(PaletteKitError):
    """A build step failed in a way the user can act on (the details are printed first)."""
