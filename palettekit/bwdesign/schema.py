"""XSD/schema sampling for generated demo process inputs."""

from __future__ import annotations

from .model import _SAMPLE_VALUES, DemoInput, _split_qname


def _local_name(tag: object) -> str:
    text = str(tag)
    return text.rsplit("}", 1)[-1] if "}" in text else text


def _schema_index(text: str) -> dict | None:
    """Index the XSD schemas embedded in a ``.bwp`` (types and global elements).

    Each schema element is keyed by its target namespace and name, with the
    in-scope namespace prefixes kept so QName attributes can be resolved.
    Returns ``None`` when *text* is not well-formed XML.
    """
    import io
    import xml.etree.ElementTree as ET

    scopes: dict = {}
    types: dict = {}
    elements: dict = {}
    stack: list[dict] = []
    pending: list[tuple[str, str]] = []
    try:
        for event, payload in ET.iterparse(
                io.StringIO(text), events=("start", "end", "start-ns")):
            if event == "start-ns":
                prefix, uri = payload
                pending.append((prefix or "", uri))
            elif event == "start":
                scope = dict(stack[-1]) if stack else {}
                for prefix, uri in pending:
                    scope[prefix] = uri
                pending.clear()
                stack.append(scope)
                scopes[payload] = scope
            else:
                element = payload
                stack.pop()
                if _local_name(element.tag) != "schema":
                    continue
                namespace = element.get("targetNamespace", "")
                for child in element:
                    name = child.get("name")
                    if not name:
                        continue
                    kind = _local_name(child.tag)
                    if kind in ("complexType", "simpleType"):
                        types[(namespace, name)] = child
                    elif kind == "element":
                        elements[(namespace, name)] = child
    except ET.ParseError:
        return None
    return {"scopes": scopes, "types": types, "elements": elements}


def _resolve_qname(value: str, scope: dict) -> tuple[str, str]:
    """Resolve an XML QName against a namespace-prefix scope."""
    text = str(value or "")
    if text.startswith("{") and "}" in text:
        return _split_qname(text)
    if ":" in text:
        prefix, local = text.split(":", 1)
        return scope.get(prefix, ""), local
    return scope.get("", ""), text


def _xsd_type_sample(type_name: str) -> tuple[str, str]:
    """A sample value + descriptor type for an XSD simple type local name."""
    local = _local_name(type_name or "string")
    lower = local.lower()
    if lower in _SAMPLE_VALUES:
        return _SAMPLE_VALUES[lower], lower
    if "boolean" in lower:
        return "true", "boolean"
    if "decimal" in lower or lower in ("double", "float"):
        return "1.0", "decimal"
    if "int" in lower or "long" in lower or "short" in lower or "byte" in lower:
        return "1", "int"
    if lower == "date":
        return _SAMPLE_VALUES["date"], "date"
    if lower == "time":
        return _SAMPLE_VALUES["time"], "time"
    if lower == "anyuri":
        return _SAMPLE_VALUES["anyuri"], "anyuri"
    return "value", "string"


def _xsd_simple_sample(simple_type, index: dict, seen: frozenset) -> tuple[str, str]:
    """Sample value for a simpleType: first enumeration, else its base type."""
    for restriction in simple_type.iter():
        if _local_name(restriction.tag) != "restriction":
            continue
        enums = [entry.get("value") for entry in restriction
                 if _local_name(entry.tag) == "enumeration"
                 and entry.get("value") is not None]
        if enums:
            return str(enums[0]), "string"
        base = restriction.get("base")
        if base:
            namespace, local = _resolve_qname(
                base, index["scopes"].get(restriction, {}))
            target = index["types"].get((namespace, local))
            if (target is not None and local not in seen
                    and _local_name(target.tag) == "simpleType"):
                return _xsd_simple_sample(target, index, seen | {local})
            return _xsd_type_sample(local)
    return _xsd_type_sample("string")


def _xsd_element_node(element, index: dict, seen: frozenset) -> DemoInput | None:
    """A DemoInput for one XSD element declaration (required shape only)."""
    name = element.get("name")
    if not name:
        ref = element.get("ref")
        if not ref:
            return None
        namespace, local = _resolve_qname(ref, index["scopes"].get(element, {}))
        target = index["elements"].get((namespace, local))
        return _xsd_element_node(target, index, seen) if target is not None else None
    if name in seen:  # recursive type: stop instead of expanding forever
        return DemoInput(name, children=())
    nested = seen | {name}
    inline_complex = next((child for child in element
                           if _local_name(child.tag) == "complexType"), None)
    if inline_complex is not None:
        return DemoInput(name, children=tuple(
            _xsd_particle(inline_complex, index, nested)))
    inline_simple = next((child for child in element
                          if _local_name(child.tag) == "simpleType"), None)
    if inline_simple is not None:
        value, type_name = _xsd_simple_sample(inline_simple, index, nested)
        return DemoInput(name, value=value, type_name=type_name)
    type_attr = element.get("type")
    if type_attr:
        namespace, local = _resolve_qname(
            type_attr, index["scopes"].get(element, {}))
        target = index["types"].get((namespace, local))
        if target is not None:
            if _local_name(target.tag) == "complexType":
                return DemoInput(name, children=tuple(
                    _xsd_particle(target, index, nested)))
            value, type_name = _xsd_simple_sample(target, index, nested)
            return DemoInput(name, value=value, type_name=type_name)
        value, type_name = _xsd_type_sample(local)
        return DemoInput(name, value=value, type_name=type_name)
    return DemoInput(name, children=())


def _xsd_particle_branch(branch, index: dict, seen: frozenset) -> list[DemoInput]:
    kind = _local_name(branch.tag)
    if kind == "element":
        if branch.get("minOccurs", "1") == "0":
            return []
        node = _xsd_element_node(branch, index, seen)
        return [node] if node is not None else []
    if kind in ("sequence", "all", "choice", "group"):
        return _xsd_particle(branch, index, seen)
    return []


def _xsd_particle(container, index: dict, seen: frozenset) -> list[DemoInput]:
    """Required element declarations under an XSD particle container."""
    nodes: list[DemoInput] = []
    for child in container:
        kind = _local_name(child.tag)
        if kind == "element":
            nodes.extend(_xsd_particle_branch(child, index, seen))
        elif kind in ("sequence", "all", "group"):
            nodes.extend(_xsd_particle(child, index, seen))
        elif kind == "choice":
            # one branch is required: take the first that yields a shape
            for branch in child:
                picked = _xsd_particle_branch(branch, index, seen)
                if picked:
                    nodes.extend(picked)
                    break
    return nodes


def _schema_input_nodes(index: dict | None, activity_name: str) -> tuple[DemoInput, ...]:
    """Required children of ``<activity>Input`` declared in the process XSD.

    The input binding's XSLT template already has ``<activity>Input`` as its
    root element, so only the element's own children are returned.
    """
    if not index:
        return ()
    key = next((key for key in index["elements"]
                if key[1] == f"{activity_name}Input"), None)
    if key is None:
        return ()
    node = _xsd_element_node(index["elements"][key], index, frozenset())
    if node is None or node.value is not None:
        return ()
    return node.children


def _merge_inputs(declared: tuple[DemoInput, ...],
                  extra: tuple[DemoInput, ...]) -> tuple[DemoInput, ...]:
    """Merge schema-derived required nodes into the descriptor's input nodes."""
    merged = list(declared)
    positions = {node.name: position for position, node in enumerate(merged)}
    for node in extra:
        position = positions.get(node.name)
        if position is None:
            positions[node.name] = len(merged)
            merged.append(node)
            continue
        existing = merged[position]
        if existing.value is None and node.children:
            children = _merge_inputs(existing.children, node.children)
            if children != existing.children:
                merged[position] = DemoInput(existing.name, children=children)
    return tuple(merged)
