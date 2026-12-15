"""Typed errors for PaletteKit."""

from __future__ import annotations


class PaletteKitError(Exception):
    """Base class for PaletteKit failures."""


class EngineError(PaletteKitError):
    """Base class for headless-engine failures."""


class EngineConfigurationError(EngineError):
    """The engine cannot be configured (missing paths, sources, JRE...)."""


class BuildError(PaletteKitError):
    """A build step failed in a way the user can act on (the details are printed first)."""
