"""Sample values and bean population for the generated unit tests."""

from __future__ import annotations

from ..descriptor import Field
from ..java_emitter import java_string
from ..logic_codegen import _build_class, _Class, getter_name, setter_name
from .context import _Ctx

# ---------------------------------------------------------------------------
# sample values / bean population
# ---------------------------------------------------------------------------

def _reserved(ctx: _Ctx) -> set[str]:
    names = {f"{ctx.name}Xml", f"{ctx.name}Input", f"{ctx.name}Output",
             f"{ctx.name}ActivityBase"}
    if ctx.variant == "async":
        names.add(f"{ctx.name}Job")
    if ctx.activity.fault and ctx.variant in ("sync", "async"):
        names |= {f"{ctx.name}Fault", f"{ctx.name}FaultException"}
    return names


def _bean(ctx: _Ctx, bean_name: str, fields: list[Field]) -> _Class:
    return _build_class(bean_name, fields, _reserved(ctx))


def _needs_bigdecimal(cls: _Class) -> bool:
    for node in cls.nodes:
        if node.kind in ("scalar", "list-scalar") and node.java_type == "BigDecimal":
            return True
        if node.nested is not None and _needs_bigdecimal(node.nested):
            return True
    return False


_DATE_SAMPLES = {
    "date": "2024-01-15",
    "datetime": "2024-01-15T10:30:00",
    "time": "10:30:00",
}


def _sample_expr(field: Field, java_type: str, type_name: str) -> str:
    """Java expression for one sample value of ``java_type``."""
    if field.enum and type_name == "string":
        return java_string(field.enum[0])
    if java_type == "String":
        sample = _DATE_SAMPLES.get(type_name, f"sample-{field.name}")
        return java_string(sample)
    return {
        "Integer": "1", "Long": "1L", "Short": "(short) 1", "Boolean": "true",
        "Double": "1.5", "Float": "1.5f", "BigDecimal": 'new BigDecimal("1.50")',
    }[java_type]


def _assert_expr(field: Field, java_type: str, type_name: str) -> str:
    """Sample expression as an ``Object`` for ``assertEquals(Object, Object)``."""
    sample = _sample_expr(field, java_type, type_name)
    wrapper = {
        "Integer": "Integer", "Long": "Long", "Short": "Short",
        "Boolean": "Boolean", "Double": "Double", "Float": "Float",
    }.get(java_type)
    return f"{wrapper}.valueOf({sample})" if wrapper else sample


def _populate_lines(var: str, cls: _Class, outer: str) -> list[str]:
    lines: list[str] = []
    for index, node in enumerate(cls.nodes):
        field = node.field
        if node.kind == "scalar":
            lines.append(f"{var}.{setter_name(field.name)}({_sample_expr(field, node.java_type, field.type)});")
        elif node.kind == "object":
            assert node.nested is not None  # _build_class sets it for objects
            child = f"{var}_{index}"
            qualified = f"{outer}.{node.java_type}"
            lines.append(f"final {qualified} {child} = new {qualified}();")
            lines += _populate_lines(child, node.nested, qualified)
            lines.append(f"{var}.{setter_name(field.name)}({child});")
        elif node.kind == "list-scalar":
            sample = _sample_expr(field, node.java_type, field.item_type)
            lines.append(f"{var}.{getter_name(field.name)}().add({sample});")
        else:  # list-object
            assert node.nested is not None  # _build_class sets it for lists of objects
            child = f"{var}_{index}"
            qualified = f"{outer}.{node.java_type}"
            lines.append(f"final {qualified} {child} = new {qualified}();")
            lines += _populate_lines(child, node.nested, qualified)
            lines.append(f"{var}.{getter_name(field.name)}().add({child});")
    return lines


def _getter_assertions(var: str, cls: _Class) -> list[str]:
    lines: list[str] = []
    for node in cls.nodes:
        field = node.field
        getter = getter_name(field.name)
        if node.kind == "scalar":
            expected = _assert_expr(field, node.java_type, field.type)
            lines.append(f"assertEquals({expected}, {var}.{getter}());")
        elif node.kind == "object":
            lines.append(f"assertNotNull({var}.{getter}());")
        else:
            lines.append(f"assertEquals(1, {var}.{getter}().size());")
    return lines


def _output_hints(var: str, cls: _Class) -> list[str]:
    lines = []
    for node in cls.nodes:
        getter = getter_name(node.field.name)
        if node.kind in ("scalar", "object"):
            lines.append(f"// assertNotNull({var}.{getter}());")
        else:
            lines.append(f"// assertFalse({var}.{getter}().isEmpty());")
    return lines
