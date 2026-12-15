"""Compatibility shim: the generator lives in `palettekit.sharedresource`."""
from .sharedresource import generate_shared_resources

__all__ = ["generate_shared_resources"]
