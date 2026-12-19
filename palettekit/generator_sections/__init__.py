"""Property-section Java generation for palette activities.

The implementation lives in cohesive submodules (control kinds, resource
references, valuesFrom refresh, rules, per-control and table emitters,
bindings and section assembly). This package keeps the historical
``palettekit.generator_sections`` import surface stable.
"""

from __future__ import annotations

from .binding import control_converters_code, control_converters_needed
from .resource_runtime import resource_runtime_ctx
from .resources import _prop_is_resource_ref as _prop_is_resource_ref
from .resources import _prop_resource_name as _prop_resource_name
from .section import section_code

__all__ = [
    "control_converters_code",
    "control_converters_needed",
    "resource_runtime_ctx",
    "section_code",
]
