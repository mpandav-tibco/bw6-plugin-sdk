# ruff: noqa: F401 - facade: re-exports the UI implementation's names
"""Local web UI for designing palette descriptors.

The YAML file stays the source of truth: the browser edits a JSON view of the
same document, and every save is validated with the real descriptor parser
before it is written.

This module is a thin facade over the sibling modules that implement it:
``documents`` (descriptor state and validation), ``roundtrip`` (comment
preserving YAML merge), ``files`` (project file tree), ``catalog`` (templates
and reference), ``jobs`` (background runner), ``preview`` (Studio preview) and
``http_server`` (HTTP handler and routes).
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import parse_qs, urlparse

import yaml

from .. import output
from ..cli_process import spawn_cli
from ..descriptor import alias_value, load
from .catalog import detected_bw_home, reference_markdown, sdk_root, template_catalog
from .documents import (
    _RT_DOCS,
    _RT_LOCK,
    STARTER,
    _doc_key,
    _document_for,
    _dump_rt,
    _load_from_text,
    _remember_document,
    _render_model,
    _ruamel_yaml,
    descriptor_state,
    dump_model,
    plan_text,
    validate_text,
)
from .files import (
    MAX_DESCRIPTOR_BYTES,
    SKIP_DIRS,
    TEXT_EXTENSIONS,
    project_tree,
    read_descriptor_text,
    read_project_file,
    write_project_file,
)
from .http_server import STATIC, make_handler, serve
from .jobs import _JOB, job_state, start_job

# Studio preview helpers: shared resources, activities (including customTabs),
# imported schema references and inheritance markers.
from .preview import (
    _add_inheritance_preview,
    _add_schema_refs,
    _control_for,
    _preview_activity,
    _preview_activity_fields,
    _preview_activity_properties,
    _preview_activity_property,
    _preview_schema_ref,
    _preview_shared_resource,
    _preview_shared_resource_field,
    _preview_shared_resource_sections,
    preview_structure,
)
from .roundtrip import (
    _attach_post,
    _attach_seq_post,
    _capture_dict_item_comment,
    _capture_map_comments,
    _capture_scalar_item_comment,
    _capture_seq_comments,
    _capture_seq_item_comment,
    _detach_entry_rest,
    _item_name,
    _leading_text,
    _match_sequence,
    _merge_mapping,
    _merge_sequence,
    _merge_value,
    _record_detached,
    _restore_map_comments,
    _restore_seq_comments,
    _seq_leading_comment,
    _split_comment,
    _sync_child_comment,
    _to_rt,
    _token_like,
)

# Kept so the module's ``__annotations__`` matches the pre-split surface.
_JOB: dict
_RT_DOCS: dict[str, dict]
