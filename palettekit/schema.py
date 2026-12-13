"""Generate activity input/output/fault XML schemas from the descriptor."""

from __future__ import annotations

from .descriptor import Field

TYPE_MAP = {
    "string": "xsd:string",
    "int": "xsd:int",
    "integer": "xsd:int",
    "long": "xsd:long",
    "short": "xsd:short",
    "boolean": "xsd:boolean",
    "bool": "xsd:boolean",
    "decimal": "xsd:decimal",
    "double": "xsd:double",
    "float": "xsd:float",
    "date": "xsd:date",
    "datetime": "xsd:dateTime",
    "time": "xsd:time",
    "anyuri": "xsd:anyURI",
}

SCALAR_TYPES = set(TYPE_MAP)


def _indent(level: int) -> str:
    return "  " * level


def _occurrence(field: Field, repeating: bool) -> str:
    if repeating:
        return ' maxOccurs="unbounded"'
    if field.optional:
        return ' minOccurs="0"'
    return ""


def _simple_type(field: Field, level: int) -> list[str]:
    out = [f"{_indent(level)}<xsd:simpleType>",
           f'{_indent(level + 1)}<xsd:restriction base="xsd:string">']
    for value in field.enum:
        out.append(f'{_indent(level + 2)}<xsd:enumeration value="{value}"/>')
    out += [f"{_indent(level + 1)}</xsd:restriction>",
            f"{_indent(level)}</xsd:simpleType>"]
    return out


def _sequence(children: list[Field], level: int) -> list[str]:
    out = [f"{_indent(level)}<xsd:sequence>"]
    for child in children:
        out += _element(child, level + 1)
    out.append(f"{_indent(level)}</xsd:sequence>")
    return out


def _element(field: Field, level: int, repeating: bool = False) -> list[str]:
    ind = _indent(level)
    attrs = f'name="{field.name}"{_occurrence(field, repeating)}'

    if field.type == "object":
        out = [f"{ind}<xsd:element {attrs}>",
               f"{_indent(level + 1)}<xsd:complexType>"]
        out += _sequence(field.fields, level + 2)
        out += [f"{_indent(level + 1)}</xsd:complexType>", f"{ind}</xsd:element>"]
        return out

    if field.type == "array":
        out = [f"{ind}<xsd:element {attrs}>",
               f"{_indent(level + 1)}<xsd:complexType>",
               f"{_indent(level + 2)}<xsd:sequence>"]
        item_name = field.item_name or "item"
        if field.fields:
            item = Field(name=item_name, type="object", fields=field.fields)
            out += _element(item, level + 3, repeating=True)
        else:
            item_type = TYPE_MAP.get(field.item_type, "xsd:string")
            out.append(f'{_indent(level + 3)}<xsd:element name="{item_name}" '
                       f'type="{item_type}" maxOccurs="unbounded"/>')
        out += [f"{_indent(level + 2)}</xsd:sequence>",
                f"{_indent(level + 1)}</xsd:complexType>",
                f"{ind}</xsd:element>"]
        return out

    if field.enum:
        out = [f"{ind}<xsd:element {attrs}>"]
        out += _simple_type(field, level + 1)
        out.append(f"{ind}</xsd:element>")
        return out

    xsd_type = TYPE_MAP.get(field.type, "xsd:string")
    return [f'{ind}<xsd:element {attrs} type="{xsd_type}"/>']


def _root(activity_name: str, kind: str, fields: list[Field]) -> list[str]:
    out = [f'  <xsd:element name="{activity_name}{kind}">',
           '    <xsd:complexType>']
    out += _sequence(fields, 3)
    out += ['    </xsd:complexType>', '  </xsd:element>']
    return out


def generate_activity_xsd(activity_name: str, namespace: str, input_fields: list[Field],
                         output_fields: list[Field], fault_fields: list[Field]) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
        f'<xsd:schema xmlns:tns="{namespace}/{activity_name}" xmlns:xsd="http://www.w3.org/2001/XMLSchema"',
        f'            targetNamespace="{namespace}/{activity_name}">',
        '',
    ]
    if input_fields:
        lines += _root(activity_name, "Input", input_fields)
        lines.append('')
    if output_fields:
        lines += _root(activity_name, "Output", output_fields)
        lines.append('')
    if fault_fields:
        lines += _root(activity_name, "Fault", fault_fields)
    lines.append('</xsd:schema>')
    return "\n".join(lines) + "\n"
