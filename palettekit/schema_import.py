"""Import activity schema fields from an external XSD or WSDL file.

Activity ``inputSchema`` / ``outputSchema`` / ``faultSchema`` point at a
local XSD file (selecting one global element) or at a WSDL file (selecting
one message, or one global element of its inline ``types`` schemas).  The
selected element's complex type is converted into plain field mappings --
the same dictionaries the inline ``input`` / ``output`` / ``fault`` lists
use -- and :mod:`palettekit.descriptor` parses them with the usual field
validation, so every downstream generator keeps working unchanged.

Only constructs the inline field model can represent are supported:
``sequence`` / ``all`` particles, scalar built-in types, named and
anonymous complex types, string enumerations from ``simpleType``
restrictions, and local ``include`` / ``import`` of other schema files.
Anything else (attributes, ``choice``, ``xs:any``, substitution groups,
mixed content, recursive types, ...) raises a ``ValueError`` naming the
file, the element and the construct.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path
from typing import Any

XSD_NS = "http://www.w3.org/2001/XMLSchema"
WSDL_NS = "http://schemas.xmlsoap.org/wsdl/"

# Built-in XSD type (by local name) -> descriptor scalar type.  The inline
# model has a fixed scalar vocabulary; the wider integer/string families
# collapse onto their closest member (documented in docs/DESCRIPTOR.md).
_SCALAR_TYPES: dict[str, str] = {
    "string": "string", "normalizedString": "string", "token": "string",
    "language": "string", "NMTOKEN": "string", "NMTOKENS": "string",
    "Name": "string", "NCName": "string", "QName": "string", "ID": "string",
    "IDREF": "string", "IDREFS": "string", "ENTITY": "string",
    "ENTITIES": "string", "anyType": "string", "base64Binary": "string",
    "hexBinary": "string", "duration": "string", "gYear": "string",
    "gYearMonth": "string", "gMonth": "string", "gMonthDay": "string",
    "gDay": "string",
    "int": "int", "integer": "int", "nonNegativeInteger": "int",
    "positiveInteger": "int", "nonPositiveInteger": "int",
    "negativeInteger": "int", "unsignedShort": "int",
    "long": "long", "unsignedInt": "long", "unsignedLong": "long",
    "short": "short", "byte": "short", "unsignedByte": "short",
    "decimal": "decimal", "float": "float", "double": "double",
    "boolean": "boolean", "date": "date", "dateTime": "datetime",
    "dateTimeStamp": "datetime", "time": "time", "anyURI": "anyuri",
}

_SPEC_KEYS = {"file", "element", "message"}


def _local_name(tag: str) -> str:
    if tag.startswith("{"):
        return tag.rpartition("}")[2]
    return tag.rpartition(":")[2]


def _namespace_uri(tag: str) -> str:
    if tag.startswith("{"):
        return tag[1:].partition("}")[0]
    return ""


def _is(element: ET.Element, local: str, *, namespace: str | None = None) -> bool:
    return _local_name(element.tag) == local and (
        namespace is None or _namespace_uri(element.tag) == namespace)


def _children(element: ET.Element, local: str) -> list[ET.Element]:
    return [child for child in element if _local_name(child.tag) == local]


def _first_child(element: ET.Element, local: str) -> ET.Element | None:
    for child in element:
        if _local_name(child.tag) == local:
            return child
    return None


def _error(source: Path, element: str, message: str) -> ValueError:
    return ValueError(f"{source}: element '{element}': {message}")


def _parse_xml(path: Path) -> ET.Element:
    try:
        return ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise ValueError(f"{path}: failed to parse XML schema: {exc}") from exc
    except OSError as exc:
        raise ValueError(f"{path}: failed to read XML schema: {exc}") from exc


def _collect_nsmap(path: Path) -> dict[str, str]:
    nsmap: dict[str, str] = {}
    try:
        for _event, item in ET.iterparse(path, events=("start-ns",)):
            prefix, uri = item
            nsmap.setdefault(prefix, uri)
    except (ET.ParseError, OSError):
        return nsmap
    return nsmap


def _split_qname(value: str) -> tuple[str | None, str]:
    """Split a QName: ``(prefix, local)``, or ``(None, local)`` when bare."""
    if value.startswith("{"):
        return None, value.partition("}")[2]
    prefix, sep, local = value.partition(":")
    return (prefix, local) if sep else (None, value)


@dataclass
class _SchemaDoc:
    source: Path                       # file the schema lives in (WSDL file too)
    element: ET.Element                # the xs:schema element
    nsmap: dict[str, str]
    namespace: str = ""                # effective target namespace


@dataclass
class _SchemaSet:
    """All schema documents reachable from one root file, by global name."""

    docs: list[_SchemaDoc] = dataclass_field(default_factory=list)
    elements: dict[tuple[str, str], tuple[ET.Element, _SchemaDoc]] = \
        dataclass_field(default_factory=dict)
    complex_types: dict[tuple[str, str], tuple[ET.Element, _SchemaDoc]] = \
        dataclass_field(default_factory=dict)
    simple_types: dict[tuple[str, str], tuple[ET.Element, _SchemaDoc]] = \
        dataclass_field(default_factory=dict)
    _files: dict[Path, _SchemaDoc] = dataclass_field(default_factory=dict)
    _inline: set[tuple[Path, int]] = dataclass_field(default_factory=set)

    # -- loading -----------------------------------------------------------

    def load_file(self, path: Path, *, effective_ns: str = "") -> _SchemaDoc:
        resolved = path.resolve()
        if resolved in self._files:
            return self._files[resolved]
        root = _parse_xml(resolved)
        if _local_name(root.tag) != "schema" or _namespace_uri(root.tag) != XSD_NS:
            raise ValueError(
                f"{resolved}: expected an XML schema document (xs:schema), "
                f"found '{_local_name(root.tag)}'")
        doc = _SchemaDoc(resolved, root, _collect_nsmap(resolved),
                         root.get("targetNamespace") or effective_ns)
        self._register(doc)
        self._files[resolved] = doc
        self._follow_references(doc)
        return doc

    def load_inline(self, schema: ET.Element, source: Path,
                    nsmap: dict[str, str], index: int) -> _SchemaDoc:
        key = (source.resolve(), index)
        if key in self._inline:
            raise ValueError(f"{source}: duplicate inline schema {index}")
        self._inline.add(key)
        doc = _SchemaDoc(source, schema, nsmap,
                         schema.get("targetNamespace") or "")
        self._register(doc)
        self._follow_references(doc)
        return doc

    def _register(self, doc: _SchemaDoc) -> None:
        self.docs.append(doc)
        tables = {"element": self.elements, "complexType": self.complex_types,
                  "simpleType": self.simple_types}
        for child in doc.element:
            table = tables.get(_local_name(child.tag))
            name = child.get("name")
            if table is not None and name:
                table.setdefault((doc.namespace, name), (child, doc))

    def _follow_references(self, doc: _SchemaDoc) -> None:
        for child in doc.element:
            if _local_name(child.tag) in ("include", "import"):
                self._follow_reference(child, doc)

    def _follow_reference(self, child: ET.Element, doc: _SchemaDoc) -> None:
        location = (child.get("schemaLocation") or "").strip()
        if not location or "://" in location and not location.startswith("file://"):
            return  # remote imports are not fetched; unresolved types fail later
        if location.startswith("file://"):
            location = location[len("file://"):]
        target = Path(location)
        if not target.is_absolute():
            target = (doc.source.parent / target)
        if not target.is_file():
            raise ValueError(
                f"{doc.source}: referenced schema file not found: "
                f"{location} ({target.resolve()})")
        hint = child.get("namespaceURI") or "" if _local_name(child.tag) == "import" else ""
        self.load_file(target, effective_ns=hint)

    # -- name resolution ---------------------------------------------------

    def _resolve_qname(self, value: str, doc: _SchemaDoc) -> tuple[str, str]:
        prefix, local = _split_qname(value)
        if prefix is None:
            return doc.nsmap.get("", "") or doc.namespace, local
        return doc.nsmap.get(prefix, ""), local

    def _lookup(self, table: dict, uri: str, local: str, doc: _SchemaDoc):
        entry = table.get((uri, local))
        if entry is not None:
            return (uri, local), entry
        if not uri:
            entry = table.get((doc.namespace, local))
            if entry is not None:
                return (doc.namespace, local), entry
        matches = [(key, value) for key, value in table.items() if key[1] == local]
        if len(matches) == 1:
            return matches[0]
        return None

    def find_element(self, name: str, preferred_ns: str = ""):
        entry = self.elements.get((preferred_ns, name))
        if entry is not None:
            return (preferred_ns, name), entry
        matches = [(key, value) for key, value in self.elements.items()
                   if key[1] == name]
        return matches[0] if len(matches) == 1 else None

    # -- occurrence ranges -------------------------------------------------

    @staticmethod
    def _occurs(element: ET.Element, source: Path, name: str) -> tuple[bool, bool]:
        """``(optional, repeating)`` from an element's occurrence range."""
        raw_min = element.get("minOccurs", "1")
        raw_max = element.get("maxOccurs", "1")
        try:
            minimum = int(raw_min)
        except ValueError:
            raise _error(source, name,
                         f"invalid minOccurs={raw_min!r} (expected a non-negative integer)") from None
        if raw_max == "unbounded":
            maximum: int | None = None
        else:
            try:
                maximum = int(raw_max)
            except ValueError:
                raise _error(source, name,
                             f"invalid maxOccurs={raw_max!r} "
                             "(expected 'unbounded' or a positive integer)") from None
        if minimum < 0 or (maximum is not None and maximum < 1):
            raise _error(source, name,
                         f"unsupported occurrence range "
                         f"minOccurs={raw_min!r} maxOccurs={raw_max!r}")
        return minimum == 0, maximum is None or maximum > 1

    # -- simple types ------------------------------------------------------

    def _builtin_scalar(self, uri: str, local: str, prefix: str | None,
                        source: Path, element: str) -> str | None:
        if uri == XSD_NS or prefix in ("xs", "xsd"):
            scalar = _SCALAR_TYPES.get(local)
            if scalar is None:
                raise _error(source, element,
                             f"unsupported built-in type 'xs:{local}' "
                             "(no descriptor scalar type maps to it)")
            return scalar
        return None

    def _resolve_simple_type(self, node: ET.Element, doc: _SchemaDoc, element: str,
                             seen: frozenset = frozenset()) -> tuple[str, list[str]]:
        for unsupported in ("union", "list"):
            if _first_child(node, unsupported) is not None:
                raise _error(doc.source, element,
                             f"xs:simpleType with xs:{unsupported} is not supported")
        restriction = _first_child(node, "restriction")
        if restriction is None:
            raise _error(doc.source, element,
                         "xs:simpleType without an xs:restriction is not supported")
        base = restriction.get("base")
        if not base:
            raise _error(doc.source, element,
                         "xs:restriction without a base type is not supported")
        enum = self._enumeration_values(restriction, doc, element)
        scalar, _ignored = self._simple_base(base, doc, element, seen)
        if enum and scalar != "string":
            raise _error(doc.source, element,
                         f"xs:enumeration is only supported on string-based simple "
                         f"types (base '{base}' maps to '{scalar}')")
        return scalar, enum

    def _enumeration_values(self, restriction: ET.Element, doc: _SchemaDoc,
                            element: str) -> list[str]:
        values = []
        for facet in _children(restriction, "enumeration"):
            value = facet.get("value")
            if value is None:
                raise _error(doc.source, element,
                             "xs:enumeration without a value is not supported")
            values.append(value)
        return values

    def _simple_base(self, base: str, doc: _SchemaDoc, element: str,
                     seen: frozenset) -> tuple[str, list[str]]:
        prefix, local = _split_qname(base)
        uri, _ = self._resolve_qname(base, doc)
        scalar = self._builtin_scalar(uri, local, prefix, doc.source, element)
        if scalar is not None:
            return scalar, []
        found = self._lookup(self.simple_types, uri, local, doc)
        if found is None:
            raise _error(doc.source, element, f"unresolved simple type '{base}'")
        key, (node, base_doc) = found
        if key in seen:
            raise _error(doc.source, element,
                         f"recursive xs:simpleType '{base}'; cyclic type "
                         "definitions are not supported")
        return self._resolve_simple_type(node, base_doc, element, seen | {key})

    # -- element types -----------------------------------------------------

    def _typed_shape(self, decl: ET.Element, doc: _SchemaDoc,
                     element: str) -> tuple[str, Any]:
        """Classify an element declaration: complex type or scalar type."""
        complex_child = _first_child(decl, "complexType")
        simple_child = _first_child(decl, "simpleType")
        type_attr = decl.get("type")
        if complex_child is not None and simple_child is not None:
            raise _error(doc.source, element,
                         "element has both an inline complexType and an inline simpleType")
        if type_attr and (complex_child is not None or simple_child is not None):
            raise _error(doc.source, element,
                         "element has both a 'type' attribute and an inline type")
        if complex_child is not None:
            return "complex", (complex_child, doc, None)
        if simple_child is not None:
            return "simple", self._resolve_simple_type(simple_child, doc, element)
        if not type_attr:
            return "simple", ("string", [])  # xs:anyType implicit
        return self._named_shape(type_attr, doc, element)

    def _named_shape(self, type_attr: str, doc: _SchemaDoc,
                     element: str) -> tuple[str, Any]:
        prefix, local = _split_qname(type_attr)
        uri, _ = self._resolve_qname(type_attr, doc)
        scalar = self._builtin_scalar(uri, local, prefix, doc.source, element)
        if scalar is not None:
            return "simple", (scalar, [])
        found = self._lookup(self.complex_types, uri, local, doc)
        if found is not None:
            key, (node, type_doc) = found
            return "complex", (node, type_doc, key)
        found = self._lookup(self.simple_types, uri, local, doc)
        if found is not None:
            _key, (node, type_doc) = found
            return "simple", self._resolve_simple_type(node, type_doc, element)
        raise _error(doc.source, element,
                     f"unresolved type '{type_attr}' (not a built-in type and "
                     "not declared in the schema files)")

    # -- complex types and particles ---------------------------------------

    def _complex_fields(self, node: ET.Element, doc: _SchemaDoc, stack: tuple,
                        element: str) -> list[dict]:
        if (node.get("mixed") or "").lower() == "true":
            raise _error(doc.source, element,
                         "mixed content (mixed=\"true\") is not supported")
        fields: list[dict] = []
        for child in node:
            fields += self._complex_child(child, doc, stack, element)
        return fields

    def _complex_child(self, child: ET.Element, doc: _SchemaDoc, stack: tuple,
                       element: str) -> list[dict]:
        local = _local_name(child.tag)
        if local in ("sequence", "all"):
            return self._particle_fields(child, doc, stack, element)
        if local == "annotation":
            return []
        if local in ("attribute", "attributeGroup"):
            raise _error(doc.source, element,
                         f"xs:{local} (attributes on complex types) is not supported; "
                         "define the data as child elements instead")
        if local == "anyAttribute":
            raise _error(doc.source, element, "xs:anyAttribute is not supported")
        if local in ("simpleContent", "complexContent"):
            raise _error(doc.source, element,
                         f"xs:{local} (derived content) is not supported")
        if local == "choice":
            raise _error(doc.source, element, "xs:choice is not supported")
        raise _error(doc.source, element, f"unsupported construct xs:{local}")

    def _particle_fields(self, particle: ET.Element, doc: _SchemaDoc, stack: tuple,
                         element: str, *, force_optional: bool = False) -> list[dict]:
        if self._occurs(particle, doc.source, element)[1]:
            raise _error(doc.source, element,
                         f"repeating xs:{_local_name(particle.tag)} groups are not "
                         "supported (only repeating elements are)")
        optional = force_optional or particle.get("minOccurs", "1") == "0"
        fields: list[dict] = []
        for child in particle:
            fields += self._particle_child(child, doc, stack, element, optional)
        return fields

    def _particle_child(self, child: ET.Element, doc: _SchemaDoc, stack: tuple,
                        element: str, optional: bool) -> list[dict]:
        local = _local_name(child.tag)
        if local == "element":
            return [self._element_field(child, doc, stack, optional)]
        if local in ("sequence", "all"):
            return self._particle_fields(child, doc, stack, element,
                                         force_optional=optional)
        if local == "annotation":
            return []
        if local == "choice":
            raise _error(doc.source, element, "xs:choice is not supported")
        if local == "any":
            raise _error(doc.source, element,
                         "xs:any (wildcard elements) is not supported")
        if local == "group":
            raise _error(doc.source, element,
                         "xs:group references are not supported")
        if local in ("attribute", "attributeGroup", "anyAttribute"):
            raise _error(doc.source, element,
                         f"xs:{local} (attributes on complex types) is not supported")
        raise _error(doc.source, element, f"unsupported construct xs:{local}")

    # -- one element declaration -> one field mapping -----------------------

    def _element_field(self, decl: ET.Element, doc: _SchemaDoc, stack: tuple,
                       force_optional: bool = False) -> dict:
        name, target, target_doc = self._element_target(decl, doc)
        optional, repeating = self._occurs(decl, doc.source, name)
        optional = optional or force_optional
        kind, payload = self._typed_shape(target, target_doc, name)
        if kind == "complex":
            return self._complex_field(name, payload, stack, optional, repeating)
        return self._simple_field(name, payload, target_doc, optional, repeating)

    @staticmethod
    def _check_element_decl(decl: ET.Element, doc: _SchemaDoc, name: str) -> None:
        if decl.get("substitutionGroup"):
            raise _error(doc.source, name,
                         "element with a substitutionGroup is not supported")
        if (decl.get("abstract") or "").lower() == "true":
            raise _error(doc.source, name, "abstract elements are not supported")

    def _referenced_element(self, ref: str, doc: _SchemaDoc):
        _prefix, local = _split_qname(ref)
        uri, _ = self._resolve_qname(ref, doc)
        found = self._lookup(self.elements, uri, local, doc)
        if found is None:
            raise _error(doc.source, local,
                         f"unresolved element reference '{ref}'")
        target, target_doc = found[1]
        self._check_element_decl(target, target_doc, local)
        return local, target, target_doc

    def _element_target(self, decl: ET.Element, doc: _SchemaDoc):
        display = decl.get("name") or decl.get("ref") or "?"
        self._check_element_decl(decl, doc, display)
        ref = decl.get("ref")
        if ref:
            return self._referenced_element(ref, doc)
        if not decl.get("name"):
            raise _error(doc.source, "?", "xs:element without a name or ref")
        return decl.get("name"), decl, doc

    def _complex_field(self, name: str, payload, stack: tuple,
                       optional: bool, repeating: bool) -> dict:
        node, doc, key = payload
        if key is not None and key in stack:
            chain = " -> ".join(item[1] for item in (*stack, key))
            raise _error(doc.source, name,
                         f"recursive type '{key[1]}' ({chain}); recursive types "
                         "are not supported")
        next_stack = (*stack, key) if key is not None else stack
        children = self._complex_fields(node, doc, next_stack, name)
        if repeating:
            return {"name": name, "type": "array", "itemName": name,
                    "optional": optional, "fields": children}
        return {"name": name, "type": "object", "optional": optional,
                "fields": children}

    def _simple_field(self, name: str, payload, doc: _SchemaDoc,
                      optional: bool, repeating: bool) -> dict:
        scalar, enum = payload
        if repeating:
            if enum:
                raise _error(doc.source, name,
                             "enumerations on repeating elements are not supported")
            return {"name": name, "type": "array", "itemName": name,
                    "itemType": scalar, "optional": optional}
        field: dict[str, Any] = {"name": name, "type": scalar, "optional": optional}
        if enum:
            field["enum"] = enum
        return field

    # -- root element --------------------------------------------------------

    def fields_for_element(self, name: str, source: Path,
                           preferred_ns: str = "") -> list[dict]:
        found = self.find_element(name, preferred_ns)
        if found is None:
            raise ValueError(
                f"{source}: element '{name}' not found in the schema file "
                f"(global elements: {self._element_names(preferred_ns) or 'none'})")
        _key, (decl, doc) = found
        self._check_element_decl(decl, doc, name)
        kind, payload = self._typed_shape(decl, doc, name)
        if kind != "complex":
            scalar = payload[0]
            raise _error(doc.source, name,
                         f"root element must have a complex type, but '{name}' "
                         f"has the simple type '{scalar}'; an imported schema "
                         "root needs sequence/all child elements")
        node, type_doc, key = payload
        stack = (key,) if key is not None else ()
        return self._complex_fields(node, type_doc, stack, name)

    def _element_names(self, preferred_ns: str) -> str:
        names = sorted(local for (ns, local) in self.elements
                       if not preferred_ns or ns == preferred_ns)
        return ", ".join(names)


def _wsdl_message_element(root: ET.Element, source: Path, message: str) -> str:
    messages = [c for c in root if _is(c, "message", namespace=WSDL_NS)]
    wanted = _split_qname(message)[1]
    for candidate in messages:
        if candidate.get("name") == wanted:
            return _wsdl_part_element(candidate, source, wanted)
    available = ", ".join(sorted(c.get("name") or "?" for c in messages))
    raise ValueError(
        f"{source}: WSDL message '{message}' not found (available: {available or 'none'})")


def _wsdl_part_element(message_el: ET.Element, source: Path, message: str) -> str:
    parts = [c for c in message_el if _is(c, "part", namespace=WSDL_NS)]
    if len(parts) != 1:
        raise ValueError(
            f"{source}: WSDL message '{message}' has {len(parts)} parts; "
            "schema import needs a message with a single element-typed part")
    element = parts[0].get("element")
    if not element:
        raise ValueError(
            f"{source}: WSDL message '{message}' part "
            f"'{parts[0].get('name')}' is type-typed "
            f"(type={parts[0].get('type')!r}), not element-typed; select an "
            "element with 'element:' instead")
    return _split_qname(element)[1]


def _load_wsdl(path: Path, root: ET.Element) -> tuple[_SchemaSet, ET.Element]:
    schema_set = _SchemaSet()
    nsmap = _collect_nsmap(path)
    types = _first_child(root, "types")
    if types is None:
        raise ValueError(f"{path}: WSDL file has no wsdl:types section")
    inline = [c for c in types if _is(c, "schema", namespace=XSD_NS)]
    if not inline:
        raise ValueError(f"{path}: WSDL wsdl:types contains no inline xs:schema")
    for index, schema in enumerate(inline):
        schema_set.load_inline(schema, path, nsmap, index)
    return schema_set, root


def _spec_selector(spec: dict, owner: str, file_ref: str) -> tuple[str | None, str | None]:
    """The single ``element``/``message`` selector of a schema reference."""
    cleaned: dict[str, str | None] = {}
    for label in ("element", "message"):
        value = spec.get(label)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError(
                f"{owner}: schema reference '{label}' must be a non-empty "
                f"string: {spec!r}")
        cleaned[label] = value.strip() if isinstance(value, str) and value.strip() else None
    if bool(cleaned["element"]) == bool(cleaned["message"]):
        raise ValueError(
            f"{owner}: schema reference needs exactly one of 'element' or "
            f"'message' (file {file_ref!r}): {spec!r}")
    return cleaned["element"], cleaned["message"]


def _validate_spec(spec: Any, owner: str) -> tuple[str, str | None, str | None]:
    """Validate an ``*Schema`` mapping; return ``(file, element, message)``."""
    if not isinstance(spec, dict):
        raise ValueError(
            f"{owner}: schema reference must be a mapping with 'file' and "
            f"either 'element' or 'message': {spec!r}")
    unknown = sorted(set(spec) - _SPEC_KEYS)
    if unknown:
        raise ValueError(
            f"{owner}: schema reference has unknown key(s) {unknown}; "
            "allowed keys are 'file', 'element' and 'message'")
    file_ref = spec.get("file")
    if not isinstance(file_ref, str) or not file_ref.strip():
        raise ValueError(
            f"{owner}: schema reference needs a non-empty 'file' path: {spec!r}")
    element, message = _spec_selector(spec, owner, file_ref.strip())
    return file_ref.strip(), element, message


def _resolve_file(file_ref: str, base_dir: Path, owner: str) -> Path:
    path = Path(file_ref)
    if not path.is_absolute():
        path = base_dir / path
    if not path.is_file():
        raise ValueError(
            f"{owner}: schema file not found: {file_ref} ({path.resolve()})")
    return path


def _fields_from_wsdl(path: Path, root: ET.Element, element: str | None,
                      message: str | None) -> list[dict]:
    schema_set, _root = _load_wsdl(path, root)
    preferred = root.get("targetNamespace") or ""
    name = element or _wsdl_message_element(root, path, message or "")
    return schema_set.fields_for_element(name, path, preferred)


def _fields_from_xsd(path: Path, element: str | None,
                     message: str | None) -> list[dict]:
    if message:
        raise ValueError(
            f"{path}: 'message' selector is only valid for WSDL files; "
            f"this file is an XSD - select a global element with 'element:'")
    schema_set = _SchemaSet()
    doc = schema_set.load_file(path)
    return schema_set.fields_for_element(element or "", path, doc.namespace)


def import_schema_fields(spec: Any, base_dir: Path, *, owner: str) -> list[dict]:
    """Convert one ``*Schema`` reference into inline field mappings.

    ``spec`` is the parsed YAML value of ``inputSchema`` (or its output /
    fault siblings): ``{file: ..., element: ...}`` for an XSD (or a WSDL's
    inline types), or ``{file: ..., message: ...}`` for a WSDL message.
    ``base_dir`` is the descriptor file's directory.  The returned mappings
    are meant to be parsed by the descriptor's normal field parser.
    """
    file_ref, element, message = _validate_spec(spec, owner)
    path = _resolve_file(file_ref, base_dir, owner)
    root = _parse_xml(path)
    if _is(root, "definitions", namespace=WSDL_NS):
        return _fields_from_wsdl(path, root, element, message)
    if _is(root, "schema", namespace=XSD_NS):
        return _fields_from_xsd(path, element, message)
    raise ValueError(
        f"{path}: expected an XSD (xs:schema) or WSDL (wsdl:definitions) "
        f"document, found '{_local_name(root.tag)}'")


