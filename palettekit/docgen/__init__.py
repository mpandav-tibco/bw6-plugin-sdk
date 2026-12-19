# ruff: noqa: F401 -- this facade re-exports names for backwards compatibility.
"""Render a self-contained HTML user guide from a loaded descriptor.

The guide is generated only from the descriptor (no screenshots, no
network): one shared stylesheet, relative links, escaped text and
deterministic output (sorted file names, LF endings, no timestamps), so
the result can be golden-tested and shipped in a palette distribution.
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ._activity import (
    KIND_TEXT,
    _activity_body,
    _binding_html,
    _custom_tabs_note,
    _description_section,
    _input_empty_text,
    _kind_section,
    _kind_text,
    _prop_ref_paragraph,
    _schema_mode_note,
)
from ._assets import STYLE_CSS
from ._common import (
    _activities,
    _attr,
    _display_name,
    _documentation,
    _esc,
    _extends_note,
    _palette,
    _resource_pages,
    _resources,
    _slug,
    _text,
    activity_page_name,
    resource_page_name,
)
from ._fields import (
    _activity_filter_note,
    _array_detail,
    _bw_resource_note,
    _columns_note,
    _field_control,
    _field_control_by_type,
    _field_notes,
    _field_notes_list,
    _field_required_html,
    _flatten_fields,
    _group_text,
    _schema_field_rows,
    _schema_notes,
    _schema_section,
    _value_map_note,
)
from ._guide_pages import (
    _error_codes_body,
    _getting_started_body,
    _installation_body,
    _log_levels_body,
    _troubleshooting_body,
)
from ._index import (
    _GUIDE_PAGES,
    _activities_table,
    _facts_table,
    _guide_pages_table,
    _index_body,
    _is_http_url,
    _links_section,
    _overview_section,
    _resources_section,
)
from ._markdown import _link, _paragraphs, _row, _table
from ._page import _FIXED_PAGES, _nav, _page
from ._properties import (
    _custom_tabs,
    _declared_control,
    _inferred_control,
    _is_first_general,
    _looks_plain,
    _property_allowed_html,
    _property_control,
    _property_ref_parts,
    _property_required_html,
    _property_rows,
    _property_table,
    _property_tabs_sections,
    _property_type_text,
    _resource_target_html,
    _tab_of,
)
from ._render import generate_docs, render_docs
from ._resource import (
    _native_ref_rows,
    _native_refs_section,
    _resource_body,
    _resource_field_rows,
    _sections_in_order,
    _sorted_section_fields,
    _used_by_html,
)
from ._rules import (
    _comparison_conditions,
    _in_values,
    _rule_words,
    _rules_text,
    _validation_text,
    _values_from_text,
)

# A package exposes its submodules as attributes, which the former
# single-file module did not; drop them so ``dir(palettekit.docgen)`` matches.
# Every submodule is imported above, so imports of them keep resolving through
# ``sys.modules``. ``__path__`` stays: this facade is a package.
for _submodule in (
    "_activity",
    "_assets",
    "_common",
    "_fields",
    "_guide_pages",
    "_index",
    "_markdown",
    "_properties",
    "_render",
    "_resource",
    "_rules",
):
    globals().pop(_submodule, None)
del _submodule
