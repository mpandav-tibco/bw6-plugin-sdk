"""Descriptor model for palette.yaml (SDK mode).

The former single-module API (including private helpers) stays importable
from ``palettekit.descriptor``; the implementation lives in submodules.
"""

from __future__ import annotations

from .activities import _VARIANT_DIR as _VARIANT_DIR
from .activities import _activity_schema_fields as _activity_schema_fields
from .activities import _normalize_activity_kind as _normalize_activity_kind
from .activities import _parse_activity as _parse_activity
from .activities import _validate_runtime_template as _validate_runtime_template
from .constants import _BUTTON_ALLOWED_KEYS as _BUTTON_ALLOWED_KEYS
from .constants import _FILE_EXTENSION as _FILE_EXTENSION
from .constants import _IDENTIFIER as _IDENTIFIER
from .constants import _QNAME as _QNAME
from .constants import _RESOURCE_FILE_EXTENSION as _RESOURCE_FILE_EXTENSION
from .constants import _SEGMENT as _SEGMENT
from .constants import _TABLE_COLUMN_KEYS as _TABLE_COLUMN_KEYS
from .constants import _VERBATIM_RULE_KIND_CONTROLS as _VERBATIM_RULE_KIND_CONTROLS
from .constants import _VERSION as _VERSION
from .constants import ACTIVITY_KIND_ALIASES as ACTIVITY_KIND_ALIASES
from .constants import ACTIVITY_KINDS as ACTIVITY_KINDS
from .constants import BUTTON_PROPERTY_CONTROLS as BUTTON_PROPERTY_CONTROLS
from .constants import EVENT_SOURCE_KINDS as EVENT_SOURCE_KINDS
from .constants import FIELD_TYPES as FIELD_TYPES
from .constants import JAVA_RESERVED as JAVA_RESERVED
from .constants import PICKER_PROPERTY_CONTROLS as PICKER_PROPERTY_CONTROLS
from .constants import PROPERTY_CONTROLS as PROPERTY_CONTROLS
from .constants import PROPERTY_TABS as PROPERTY_TABS
from .constants import PROPERTY_TYPES as PROPERTY_TYPES
from .constants import RESERVED_CUSTOM_SECTION_NAMES as RESERVED_CUSTOM_SECTION_NAMES
from .constants import RESERVED_CUSTOM_TAB_NAMES as RESERVED_CUSTOM_TAB_NAMES
from .constants import RUNTIME_VARIANTS as RUNTIME_VARIANTS
from .constants import SCHEMA_MODES as SCHEMA_MODES
from .constants import SPINNER_PROPERTY_TYPES as SPINNER_PROPERTY_TYPES
from .constants import TABLE_COLUMN_TYPES as TABLE_COLUMN_TYPES
from .constants import TABLE_REF_PROPERTY_CONTROLS as TABLE_REF_PROPERTY_CONTROLS
from .custom import _parse_custom_section as _parse_custom_section
from .custom import _parse_custom_sections as _parse_custom_sections
from .custom import _parse_custom_tab as _parse_custom_tab
from .custom import _parse_custom_tabs as _parse_custom_tabs
from .custom import _parse_test_connection as _parse_test_connection
from .custom import _test_connection_label as _test_connection_label
from .custom import _validated_custom_entry as _validated_custom_entry
from .documentation import _merge_documentation as _merge_documentation
from .documentation import _parse_documentation as _parse_documentation
from .documentation import _parse_documentation_link as _parse_documentation_link
from .fields import _build_field as _build_field
from .fields import _field_columns as _field_columns
from .fields import _field_group as _field_group
from .fields import _field_resource_reference as _field_resource_reference
from .fields import _mapping_or_none as _mapping_or_none
from .fields import _parse_fields as _parse_fields
from .fields import _register_field_name as _register_field_name
from .fields import _validate_array_nested_fields as _validate_array_nested_fields
from .fields import _validate_field_item as _validate_field_item
from .fields import _validate_field_type as _validate_field_type
from .loader import SUPPORTED_SCHEMA_VERSIONS as SUPPORTED_SCHEMA_VERSIONS
from .loader import _demo_app_dir as _demo_app_dir
from .loader import _load_yaml_file as _load_yaml_file
from .loader import _parse_palette as _parse_palette
from .loader import _parse_resolved_activities as _parse_resolved_activities
from .loader import _read_descriptor_data as _read_descriptor_data
from .loader import _resolve_items as _resolve_items
from .loader import _resolve_ref as _resolve_ref
from .loader import _resolve_values_from_resource as _resolve_values_from_resource
from .loader import (
    _validate_activities_against_shared_resources as _validate_activities_against_shared_resources,
)
from .loader import _validate_activity_resource as _validate_activity_resource
from .loader import _validate_property_shared_resource as _validate_property_shared_resource
from .loader import _validate_schema_version as _validate_schema_version
from .loader import load as load
from .model import Activity as Activity
from .model import CustomSection as CustomSection
from .model import CustomTab as CustomTab
from .model import Descriptor as Descriptor
from .model import DocumentationLink as DocumentationLink
from .model import Field as Field
from .model import Palette as Palette
from .model import PaletteDocumentation as PaletteDocumentation
from .model import Property as Property
from .model import SharedResource as SharedResource
from .model import TableColumn as TableColumn
from .model import TestConnection as TestConnection
from .model import ValueSource as ValueSource
from .model import VisibilityRule as VisibilityRule
from .properties import _build_property as _build_property
from .properties import _canonical_control as _canonical_control
from .properties import _column_width as _column_width
from .properties import _normalize_property_type as _normalize_property_type
from .properties import _parse_activity_filter as _parse_activity_filter
from .properties import _parse_file_extensions as _parse_file_extensions
from .properties import _parse_properties as _parse_properties
from .properties import _parse_table_column as _parse_table_column
from .properties import _parse_table_columns as _parse_table_columns
from .properties import _parse_value_source as _parse_value_source
from .properties import _property_item_inputs as _property_item_inputs
from .properties import _PropertyItemInputs as _PropertyItemInputs
from .properties import _validate_button_label as _validate_button_label
from .properties import _validate_button_property as _validate_button_property
from .properties import _validate_picker_control as _validate_picker_control
from .properties import _validate_picker_keys as _validate_picker_keys
from .properties import _validate_picker_property as _validate_picker_property
from .properties import _validate_property_control as _validate_property_control
from .properties import (
    _validate_property_resource_reference as _validate_property_resource_reference,
)
from .properties import _validate_property_tab as _validate_property_tab
from .properties import _validate_property_validation as _validate_property_validation
from .properties import _validate_property_values_from as _validate_property_values_from
from .properties import _validate_table_default_columns as _validate_table_default_columns
from .properties import _validate_table_ref_control as _validate_table_ref_control
from .properties import _validate_table_ref_keys as _validate_table_ref_keys
from .properties import _validate_table_ref_scalar as _validate_table_ref_scalar
from .property_rules import _PROPERTY_RULE_ATTRS as _PROPERTY_RULE_ATTRS
from .property_rules import _is_supported_rule_controller as _is_supported_rule_controller
from .property_rules import _picker_property_name as _picker_property_name
from .property_rules import _property_rule_kind as _property_rule_kind
from .property_rules import _resolve_property_rule_target as _resolve_property_rule_target
from .property_rules import _validate_checkbox_rule_values as _validate_checkbox_rule_values
from .property_rules import _validate_property_rule as _validate_property_rule
from .property_rules import _validate_property_rules as _validate_property_rules
from .property_rules import _validate_rule_controller as _validate_rule_controller
from .property_rules import implicit_resource_picker as implicit_resource_picker
from .property_rules import is_resource_ref_property as is_resource_ref_property
from .property_rules import resource_picker_warnings as resource_picker_warnings
from .shared_resources import _flattened_feature_name as _flattened_feature_name
from .shared_resources import _flattened_names as _flattened_names
from .shared_resources import _generated_section_class as _generated_section_class
from .shared_resources import _parse_one_shared_resource as _parse_one_shared_resource
from .shared_resources import _parse_resolved_shared_resources as _parse_resolved_shared_resources
from .shared_resources import _validate_custom_section_clashes as _validate_custom_section_clashes
from .shared_resources import _validate_shared_resource_rules as _validate_shared_resource_rules
from .shared_resources import _validate_test_connection_clash as _validate_test_connection_clash
from .shared_resources import _validate_test_connection_fields as _validate_test_connection_fields
from .validation import _icon_or_none as _icon_or_none
from .validation import _parse_rule as _parse_rule
from .validation import _parse_visible_when as _parse_visible_when
from .validation import _require_identifier as _require_identifier
from .validation import _require_qname as _require_qname
from .validation import _require_segment as _require_segment
from .validation import _validate_resource_reference as _validate_resource_reference
from .validation import alias_value as alias_value

__all__ = [
    "ACTIVITY_KINDS",
    "ACTIVITY_KIND_ALIASES",
    "Activity",
    "BUTTON_PROPERTY_CONTROLS",
    "CustomSection",
    "CustomTab",
    "Descriptor",
    "DocumentationLink",
    "EVENT_SOURCE_KINDS",
    "FIELD_TYPES",
    "Field",
    "JAVA_RESERVED",
    "PICKER_PROPERTY_CONTROLS",
    "PROPERTY_CONTROLS",
    "PROPERTY_TABS",
    "PROPERTY_TYPES",
    "Palette",
    "PaletteDocumentation",
    "Property",
    "RESERVED_CUSTOM_SECTION_NAMES",
    "RESERVED_CUSTOM_TAB_NAMES",
    "RUNTIME_VARIANTS",
    "SCHEMA_MODES",
    "SPINNER_PROPERTY_TYPES",
    "SUPPORTED_SCHEMA_VERSIONS",
    "SharedResource",
    "TABLE_COLUMN_TYPES",
    "TABLE_REF_PROPERTY_CONTROLS",
    "TableColumn",
    "TestConnection",
    "ValueSource",
    "VisibilityRule",
    "alias_value",
    "implicit_resource_picker",
    "is_resource_ref_property",
    "load",
    "resource_picker_warnings",
]
