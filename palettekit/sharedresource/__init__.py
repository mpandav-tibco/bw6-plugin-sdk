"""Generate simple BW6 shared-resource projects from descriptor sharedResources.

This is a minimal, descriptor-driven implementation for scalar-field resources
(string/int/boolean/long/float/double/decimal). It generates model/design/runtime
Eclipse projects compatible with the existing build pipeline.
"""
from __future__ import annotations

from pathlib import Path

from ..descriptor import Descriptor
from ..render_model import RenderModel, as_render_model
from .common import _feature, _pkg, _validate, qualified_version
from .design import _design_project
from .model import _model_project
from .runtime import _runtime_project

__all__ = ["generate_shared_resources"]


def generate_shared_resources(descriptor: Descriptor | RenderModel, workspace: Path) -> list[Path]:
    """Generate shared-resource projects into workspace. Returns created project dirs."""
    rm = as_render_model(descriptor)
    created: list[Path] = []
    for r in rm.shared_resources:
        _validate(r)
        _model_project(workspace, rm, r)
        _design_project(workspace, rm, r)
        _runtime_project(workspace, rm, r)
        pkg = _pkg(rm.palette.package, r)
        # features: one design feature (design bundle) and one model feature
        # (model + runtime bundles); the runtime feature is folded into the
        # model feature.
        for suffix, label, plugins in [
            ("design.feature", f"{r.display_name} Design", [f"{pkg}.design"]),
            ("model.feature", f"{r.display_name} Model", [f"{pkg}.model", f"{pkg}.runtime"]),
        ]:
            proj = workspace / f"{pkg}.{suffix}"
            _feature(proj, f"{pkg}.{suffix}", label, qualified_version(rm.palette.version), rm.palette.provider, plugins)
            created.append(proj)
        for suffix in ("model", "design", "runtime"):
            created.append(workspace / f"{pkg}.{suffix}")
    return created
