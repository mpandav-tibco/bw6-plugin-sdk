"""Internal render model (single source of truth for generation inputs)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .descriptor import Descriptor, Activity, SharedResource


@dataclass(frozen=True)
class RenderModel:
    """Canonical render context for one activity within a palette descriptor.

    This is the single object passed through generation/render code paths.
    """
    descriptor: Descriptor
    activity: Activity
    shared_resources: tuple[SharedResource, ...]

    @property
    def palette(self):
        return self.descriptor.palette

    @property
    def source(self):
        return self.descriptor.source

    def with_activity(self, activity: Activity) -> "RenderModel":
        return RenderModel(
            descriptor=self.descriptor,
            activity=activity,
            shared_resources=self.shared_resources,
        )


def build_render_model(descriptor: Descriptor, activity: Activity | None = None) -> RenderModel:
    """Normalize a Descriptor (+ optional activity) into a RenderModel."""
    return RenderModel(
        descriptor=descriptor,
        activity=activity or descriptor.activity,
        shared_resources=tuple(descriptor.shared_resources),
    )


def as_render_model(obj: Descriptor | RenderModel, activity: Activity | None = None) -> RenderModel:
    """Accept RenderModel or Descriptor for backward-compatible public entry points."""
    if isinstance(obj, RenderModel):
        return obj if activity is None or activity is obj.activity else obj.with_activity(activity)
    return build_render_model(obj, activity=activity)
