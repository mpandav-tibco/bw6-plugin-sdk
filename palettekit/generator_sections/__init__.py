"""Section/resource-context generation helpers for palette activities."""

from __future__ import annotations

from dataclasses import dataclass as dataclass
from dataclasses import field as field
from typing import Any as Any

from ..custom_tabs import design_package as design_package
from ..descriptor import Descriptor as Descriptor
from ..descriptor import Property as Property
from ..descriptor import ValueSource as ValueSource
from ..descriptor import implicit_resource_picker as implicit_resource_picker
from ..descriptor import is_resource_ref_property as is_resource_ref_property
from ..java_emitter import Access as Access
from ..java_emitter import AnonClass as AnonClass
from ..java_emitter import ArrayInit as ArrayInit
from ..java_emitter import Assign as Assign
from ..java_emitter import BinOp as BinOp
from ..java_emitter import Block as Block
from ..java_emitter import Call as Call
from ..java_emitter import CallStmt as CallStmt
from ..java_emitter import Cast as Cast
from ..java_emitter import Comment as Comment
from ..java_emitter import Decl as Decl
from ..java_emitter import Expr as Expr
from ..java_emitter import Field as JavaField  # noqa: F401
from ..java_emitter import If as If
from ..java_emitter import Lit as Lit
from ..java_emitter import Method as Method
from ..java_emitter import New as New
from ..java_emitter import Not as Not
from ..java_emitter import Param as Param
from ..java_emitter import Raw as Raw
from ..java_emitter import Ref as Ref
from ..java_emitter import Return as Return
from ..java_emitter import Stmt as Stmt
from ..java_emitter import Ternary as Ternary
from ..java_emitter import While as While
from ..java_emitter import java_string as java_string
from ..java_emitter import render_member as render_member
from ..java_emitter import render_statements as render_statements
from ..property_buttons import handler_class_name as handler_class_name
from ..render_model import RenderModel as RenderModel
from ..render_model import as_render_model as as_render_model
from ..sharedresource.sections import _scalar_enable_helper as _scalar_enable_helper
from ..sharedresource.sections import _scalar_rule_condition as _scalar_rule_condition
from .buttons import _PLAIN_EMITTERS as _PLAIN_EMITTERS
from .buttons import _button_click_method as _button_click_method
from .buttons import _emit_activity_reference as _emit_activity_reference
from .buttons import _emit_button as _emit_button
from .buttons import _emit_plain_control as _emit_plain_control
from .contexts import _emit_parent_composite as _emit_parent_composite
from .contexts import _emit_target_row as _emit_target_row
from .contexts import _make_prop_context as _make_prop_context
from .contexts import _prop_str_list as _prop_str_list
from .contexts import _PropContext as _PropContext
from .contexts import _SectionContext as _SectionContext
from .controls import _datetime_store_helper as _datetime_store_helper
from .controls import _datetime_sync_helper as _datetime_sync_helper
from .controls import _emit_checkbox as _emit_checkbox
from .controls import _emit_combo as _emit_combo
from .controls import _emit_datetime as _emit_datetime
from .controls import _emit_directory as _emit_directory
from .controls import _emit_file as _emit_file
from .controls import _emit_password as _emit_password
from .controls import _emit_radio as _emit_radio
from .controls import _emit_resource_ref as _emit_resource_ref
from .controls import _emit_spinner as _emit_spinner
from .controls import _emit_text as _emit_text
from .controls import _picker_title as _picker_title
from .controls import _resource_qname_parts as _resource_qname_parts
from .converters import _binds_converted_control as _binds_converted_control
from .converters import control_converters_code as control_converters_code
from .converters import control_converters_needed as control_converters_needed
from .helpers import _CONTROL_KINDS as _CONTROL_KINDS
from .helpers import _CONVERTER_METHODS as _CONVERTER_METHODS
from .helpers import _SPINNER_TYPES as _SPINNER_TYPES
from .helpers import _activity_rule_controller as _activity_rule_controller
from .helpers import _activity_rule_declarations as _activity_rule_declarations
from .helpers import _activity_rule_listeners as _activity_rule_listeners
from .helpers import _activity_rule_updates as _activity_rule_updates
from .helpers import _activity_visibility_methods as _activity_visibility_methods
from .helpers import _button_listener as _button_listener
from .helpers import _control_name as _control_name
from .helpers import _populate_method as _populate_method
from .helpers import _primitive_qname as _primitive_qname
from .helpers import _prop_is_resource_ref as _prop_is_resource_ref
from .helpers import _prop_resource_name as _prop_resource_name
from .helpers import _property_kind as _property_kind
from .helpers import _qname_const_name as _qname_const_name
from .helpers import _resource_qname as _resource_qname
from .helpers import _source_features as _source_features
from .helpers import _values_refresh_code as _values_refresh_code
from .helpers import _values_refresh_dispatch as _values_refresh_dispatch
from .helpers import _values_resource_property as _values_resource_property
from .helpers import _values_watch_lines as _values_watch_lines
from .properties import _bind_control as _bind_control
from .properties import _emit_binding as _emit_binding
from .properties import _emit_datetime_binding as _emit_datetime_binding
from .properties import _emit_property as _emit_property
from .resources import _all_fields as _all_fields
from .resources import _empty_resource_ctx as _empty_resource_ctx
from .resources import _exact_ref_property as _exact_ref_property
from .resources import _named_ref_property as _named_ref_property
from .resources import _ref_property as _ref_property
from .resources import _resource_getter as _resource_getter
from .resources import _runtime_resource_name as _runtime_resource_name
from .resources import _sr_runtime_import as _sr_runtime_import
from .resources import resource_runtime_ctx as resource_runtime_ctx
from .sections import _finish_section as _finish_section
from .sections import section_code as section_code
from .tables import _COLUMN_PARSE as _COLUMN_PARSE
from .tables import _PRIMITIVE_COLUMN_TYPES as _PRIMITIVE_COLUMN_TYPES
from .tables import _apply_column_body as _apply_column_body
from .tables import _column_display as _column_display
from .tables import _column_getter as _column_getter
from .tables import _column_is_boolean as _column_is_boolean
from .tables import _column_is_checkbox as _column_is_checkbox
from .tables import _column_label as _column_label
from .tables import _column_text as _column_text
from .tables import _emit_table as _emit_table
from .tables import _emit_table_buttons as _emit_table_buttons
from .tables import _entry_type_name as _entry_type_name
from .tables import _model_package_name as _model_package_name
from .tables import _table_cell_modifier as _table_cell_modifier
from .tables import _table_helpers as _table_helpers
from .tables import _table_label_provider as _table_label_provider

# The facade mirrors the old flat module's namespace exactly, so the
# submodule attributes registered by the imports above (and the package
# __path__) are dropped again.
globals().pop("helpers", None)
globals().pop("contexts", None)
globals().pop("controls", None)
globals().pop("tables", None)
globals().pop("buttons", None)
globals().pop("properties", None)
globals().pop("converters", None)
globals().pop("sections", None)
globals().pop("resources", None)
# __path__ stays: this facade is a package and must not pretend otherwise.
