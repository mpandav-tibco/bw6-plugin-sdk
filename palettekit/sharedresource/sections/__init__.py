# ruff: noqa: F401
"""Design-time section generation for shared resources."""
from __future__ import annotations

import re
from pathlib import Path

from ...descriptor import Field
from ...java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Catch,
    Decl,
    Expr,
    For,
    ForC,
    If,
    JavaFile,
    Lit,
    Method,
    New,
    Not,
    Param,
    Raw,
    Ref,
    Return,
    Stmt,
    Ternary,
    Try,
    TypeDecl,
    While,
    render_statements,
)
from ...java_emitter import Class as JavaClass
from ...java_emitter import Field as JavaField
from ..common import _cap, _jfield, _jstmt, _label, _literal, _write
from ..keyvalue import _keyvalue_fragments
from ._fields import (
    _scalar_field,
    _scalar_field_boolean,
    _scalar_field_enum,
    _scalar_field_file,
    _scalar_field_int,
    _scalar_field_keyvalue,
    _scalar_field_resource,
    _scalar_field_text,
    _scalar_group_prefix,
)
from ._pages import _write_scalar_section
from ._rules import (
    _row_label_method,
    _scalar_enable_helper,
    _scalar_enabled_block,
    _scalar_hide_target,
    _scalar_is_helper_field,
    _scalar_is_modprop_cell,
    _scalar_required_block,
    _scalar_rule_condition,
    _scalar_rule_control,
    _scalar_rule_target,
    _scalar_rule_update,
    _scalar_rules,
    _scalar_value_maps,
    _scalar_visibility,
    _scalar_visible_block,
)
from ._tables import (
    _table_cell_modifier,
    _table_columns,
    _table_create_method,
    _table_label_provider,
    _table_row_methods,
    _write_table_section,
)

# The submodules are implementation details: drop the attributes the import
# system sets on this package so ``dir(sections)`` matches the old single
# module (``__path__`` stays - this facade is a package and must not pretend
# otherwise).
for _name in ("_fields", "_pages", "_rules", "_tables"):
    globals().pop(_name, None)
del _name
