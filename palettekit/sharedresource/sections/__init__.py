"""Design-time section generation for shared resources.

The implementation lives in cohesive submodules (table sections, scalar field
builders, visibility rules and section page assembly); this package keeps the
historical ``palettekit.sharedresource.sections`` import surface stable.
"""

from __future__ import annotations

import re as re
from pathlib import Path as Path

from ...descriptor import Field as Field
from ...java_emitter import Access as Access
from ...java_emitter import AnonClass as AnonClass
from ...java_emitter import ArrayInit as ArrayInit
from ...java_emitter import Assign as Assign
from ...java_emitter import BinOp as BinOp
from ...java_emitter import Block as Block
from ...java_emitter import Call as Call
from ...java_emitter import CallStmt as CallStmt
from ...java_emitter import Cast as Cast
from ...java_emitter import Catch as Catch
from ...java_emitter import Class as JavaClass  # noqa: F401
from ...java_emitter import Decl as Decl
from ...java_emitter import Expr as Expr
from ...java_emitter import Field as JavaField  # noqa: F401
from ...java_emitter import For as For
from ...java_emitter import ForC as ForC
from ...java_emitter import If as If
from ...java_emitter import JavaFile as JavaFile
from ...java_emitter import Lit as Lit
from ...java_emitter import Method as Method
from ...java_emitter import New as New
from ...java_emitter import Not as Not
from ...java_emitter import Param as Param
from ...java_emitter import Raw as Raw
from ...java_emitter import Ref as Ref
from ...java_emitter import Return as Return
from ...java_emitter import Stmt as Stmt
from ...java_emitter import Ternary as Ternary
from ...java_emitter import Try as Try
from ...java_emitter import TypeDecl as TypeDecl
from ...java_emitter import While as While
from ...java_emitter import render_statements as render_statements
from ..common import _cap as _cap
from ..common import _jfield as _jfield
from ..common import _jstmt as _jstmt
from ..common import _label as _label
from ..common import _literal as _literal
from ..common import _write as _write
from ..keyvalue import _keyvalue_fragments as _keyvalue_fragments
from .fields import _scalar_field as _scalar_field
from .fields import _scalar_field_boolean as _scalar_field_boolean
from .fields import _scalar_field_enum as _scalar_field_enum
from .fields import _scalar_field_file as _scalar_field_file
from .fields import _scalar_field_int as _scalar_field_int
from .fields import _scalar_field_keyvalue as _scalar_field_keyvalue
from .fields import _scalar_field_resource as _scalar_field_resource
from .fields import _scalar_field_text as _scalar_field_text
from .fields import _scalar_group_prefix as _scalar_group_prefix
from .pages import _write_scalar_section as _write_scalar_section
from .rules import _row_label_method as _row_label_method
from .rules import _scalar_enable_helper as _scalar_enable_helper
from .rules import _scalar_enabled_block as _scalar_enabled_block
from .rules import _scalar_hide_target as _scalar_hide_target
from .rules import _scalar_is_helper_field as _scalar_is_helper_field
from .rules import _scalar_is_modprop_cell as _scalar_is_modprop_cell
from .rules import _scalar_required_block as _scalar_required_block
from .rules import _scalar_rule_condition as _scalar_rule_condition
from .rules import _scalar_rule_control as _scalar_rule_control
from .rules import _scalar_rule_target as _scalar_rule_target
from .rules import _scalar_rule_update as _scalar_rule_update
from .rules import _scalar_rules as _scalar_rules
from .rules import _scalar_value_maps as _scalar_value_maps
from .rules import _scalar_visibility as _scalar_visibility
from .rules import _scalar_visible_block as _scalar_visible_block
from .tables import _table_cell_modifier as _table_cell_modifier
from .tables import _table_columns as _table_columns
from .tables import _table_create_method as _table_create_method
from .tables import _table_label_provider as _table_label_provider
from .tables import _table_row_methods as _table_row_methods
from .tables import _write_table_section as _write_table_section
