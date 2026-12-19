"""Render a self-contained HTML user guide from a loaded descriptor.

The guide is generated only from the descriptor (no screenshots, no
network): one shared stylesheet, relative links, escaped text and
deterministic output (sorted file names, LF endings, no timestamps), so
the result can be golden-tested and shipped in a palette distribution.

The implementation lives in cohesive submodules (rendering primitives,
metadata helpers, per-page builders and orchestration); this package keeps
the historical ``palettekit.docgen`` import surface stable.
"""

from __future__ import annotations

import html as html
import re as re
from pathlib import Path as Path
from typing import Any as Any
from urllib.parse import urlparse as urlparse

from .metadata import KIND_TEXT as KIND_TEXT
from .metadata import _activities as _activities
from .metadata import _activity_filter_note as _activity_filter_note
from .metadata import _array_detail as _array_detail
from .metadata import _bw_resource_note as _bw_resource_note
from .metadata import _columns_note as _columns_note
from .metadata import _comparison_conditions as _comparison_conditions
from .metadata import _custom_tabs as _custom_tabs
from .metadata import _declared_control as _declared_control
from .metadata import _display_name as _display_name
from .metadata import _documentation as _documentation
from .metadata import _field_control as _field_control
from .metadata import _field_control_by_type as _field_control_by_type
from .metadata import _field_notes as _field_notes
from .metadata import _field_notes_list as _field_notes_list
from .metadata import _field_required_html as _field_required_html
from .metadata import _flatten_fields as _flatten_fields
from .metadata import _group_text as _group_text
from .metadata import _in_values as _in_values
from .metadata import _inferred_control as _inferred_control
from .metadata import _is_first_general as _is_first_general
from .metadata import _kind_text as _kind_text
from .metadata import _looks_plain as _looks_plain
from .metadata import _palette as _palette
from .metadata import _property_allowed_html as _property_allowed_html
from .metadata import _property_control as _property_control
from .metadata import _property_ref_parts as _property_ref_parts
from .metadata import _property_required_html as _property_required_html
from .metadata import _property_type_text as _property_type_text
from .metadata import _resource_pages as _resource_pages
from .metadata import _resource_target_html as _resource_target_html
from .metadata import _resources as _resources
from .metadata import _rule_words as _rule_words
from .metadata import _rules_text as _rules_text
from .metadata import _schema_notes as _schema_notes
from .metadata import _sections_in_order as _sections_in_order
from .metadata import _sorted_section_fields as _sorted_section_fields
from .metadata import _tab_of as _tab_of
from .metadata import _validation_text as _validation_text
from .metadata import _value_map_note as _value_map_note
from .metadata import _values_from_text as _values_from_text
from .metadata import activity_page_name as activity_page_name
from .metadata import resource_page_name as resource_page_name
from .orchestrate import generate_docs as generate_docs
from .orchestrate import render_docs as render_docs
from .page import _FIXED_PAGES as _FIXED_PAGES
from .page import _nav as _nav
from .page import _page as _page
from .pages_activity import _activity_body as _activity_body
from .pages_activity import _binding_html as _binding_html
from .pages_activity import _custom_tabs_note as _custom_tabs_note
from .pages_activity import _description_section as _description_section
from .pages_activity import _extends_note as _extends_note
from .pages_activity import _input_empty_text as _input_empty_text
from .pages_activity import _kind_section as _kind_section
from .pages_activity import _prop_ref_paragraph as _prop_ref_paragraph
from .pages_activity import _property_rows as _property_rows
from .pages_activity import _property_table as _property_table
from .pages_activity import _property_tabs_sections as _property_tabs_sections
from .pages_activity import _schema_field_rows as _schema_field_rows
from .pages_activity import _schema_mode_note as _schema_mode_note
from .pages_activity import _schema_section as _schema_section
from .pages_guide import _error_codes_body as _error_codes_body
from .pages_guide import _getting_started_body as _getting_started_body
from .pages_guide import _installation_body as _installation_body
from .pages_guide import _log_levels_body as _log_levels_body
from .pages_guide import _troubleshooting_body as _troubleshooting_body
from .pages_index import _GUIDE_PAGES as _GUIDE_PAGES
from .pages_index import _activities_table as _activities_table
from .pages_index import _facts_table as _facts_table
from .pages_index import _guide_pages_table as _guide_pages_table
from .pages_index import _index_body as _index_body
from .pages_index import _is_http_url as _is_http_url
from .pages_index import _links_section as _links_section
from .pages_index import _overview_section as _overview_section
from .pages_index import _resources_section as _resources_section
from .pages_resource import _native_ref_rows as _native_ref_rows
from .pages_resource import _native_refs_section as _native_refs_section
from .pages_resource import _resource_body as _resource_body
from .pages_resource import _resource_field_rows as _resource_field_rows
from .pages_resource import _used_by_html as _used_by_html
from .primitives import STYLE_CSS as STYLE_CSS
from .primitives import _attr as _attr
from .primitives import _esc as _esc
from .primitives import _link as _link
from .primitives import _paragraphs as _paragraphs
from .primitives import _row as _row
from .primitives import _slug as _slug
from .primitives import _table as _table
from .primitives import _text as _text
