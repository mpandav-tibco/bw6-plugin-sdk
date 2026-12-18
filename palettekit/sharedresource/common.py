"""Shared helpers for the shared-resource generator package."""
from __future__ import annotations

import re
from pathlib import Path

from ..descriptor import Descriptor, Field, SharedResource
from ..java_emitter import Field as JavaField
from ..java_emitter import java_escape, render_member, render_statements

JAVA_TYPE = {
    "string": "String",
    "password": "String",
    "int": "int", "integer": "int",
    "long": "long",
    "short": "short",
    "boolean": "boolean", "bool": "boolean",
    "float": "float",
    "double": "double",
    "decimal": "java.math.BigDecimal",
}


ECORE_TYPE = {
    "string": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "password": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "int": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "integer": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "long": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//ELong",
    "short": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EShort",
    "boolean": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "bool": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "float": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EFloat",
    "double": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EDouble",
    "decimal": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBigDecimal",
}


DEFAULT_LITERAL = {
    "string": "", "password": "",
    "int": "0", "integer": "0", "long": "0", "short": "0",
    "boolean": "false", "bool": "false",
    "float": "0.0", "double": "0.0", "decimal": "0",
}


def _jesc(s: str) -> str:
    return java_escape(str(s))


def _jfield(type_: str, name: str, init=None, modifiers=("private",)) -> str:
    """A field declaration line indented for a class body."""
    return render_member(JavaField(type_, name, init=init, modifiers=modifiers), level=1)


def _jstmt(*stmts, level: int = 2) -> str:
    """A statement block indented for a method body."""
    return render_statements(stmts, level=level)


def _humanize(name: str) -> str:
    import re
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    s = s.replace("_", " ").replace("-", " ").strip()
    return s[:1].upper() + s[1:] if s else str(name)


def _label(field) -> str:
    label = str(getattr(field, "label", "") or "").strip()
    name = str(getattr(field, "name", "") or "").strip()
    # Only fall back to the humanized field name when the descriptor gives no
    # label (or repeats the raw name verbatim). A label that merely differs in
    # case - e.g. STARTTLS for startTls - is a deliberate label and must win.
    if not label or label == name:
        return _humanize(name)
    return label


def _literal(name: str) -> str:
    import re
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _pkg(base: str, resource: SharedResource) -> str:
    return f"{base}.sharedresource.{resource.name.lower()}"


def _ns(descriptor: Descriptor, resource: SharedResource) -> str:
    return f"{descriptor.palette.namespace}/sharedresource/{resource.name.lower()}"


_BINDING_CREATE = re.compile(
    r'(\w+BindingField) = BWFieldFactory\.getInstance\(\)\.createSRAttributeBindingField\((.*)\);')
_BINDING_NAME = re.compile(r'(\w+BindingField) = ')


def _top_level_argc(call_args: str) -> int:
    """Count the arguments of a call, ignoring commas nested in parentheses."""
    depth, argc = 0, 1
    for ch in call_args:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        elif ch == ',' and depth == 0:
            argc += 1
    return argc


def _binding_layout_lines(lines: list[str], i: int, line: str,
                          m: re.Match[str]) -> list[str]:
    """Return the (possibly label-augmented) line plus any layout-data line."""
    name, call_args = m.group(1), m.group(2)
    # always pass the label to the binding field
    if _top_level_argc(call_args) == 3:
        line = line[:m.start(2) + len(call_args)] + f', {name[:-len("BindingField")]}Label' + line[m.end(2):]
    result = [line]
    nxt = lines[i + 1] if i + 1 < len(lines) else ''
    if f'{name}.setLayoutData' not in nxt:
        result.append(f'        {name}.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));')
    return result


def _fix_binding_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for i, line in enumerate(lines):
        m = _BINDING_CREATE.search(line)
        if m:
            out.extend(_binding_layout_lines(lines, i, line, m))
        else:
            out.append(line)
    return out


def _init_bindings_end(out: list[str]) -> int | None:
    """Index of the line closing `initBindings()`, or None when not found."""
    idx = next((i for i, line in enumerate(out) if 'void initBindings()' in line), None)
    if idx is None:
        return None
    brace = next((i for i in range(idx, len(out)) if '{' in out[i]), None)
    if brace is None:
        return None
    depth = 0
    for i in range(brace, len(out)):
        depth += out[i].count('{') - out[i].count('}')
        if depth == 0:
            return i
    return None


def _insert_refresh_lines(out: list[str]) -> None:
    binding_names = [m.group(1) for line in out if (m := _BINDING_NAME.search(line))]
    if not binding_names:
        return
    insert_at = _init_bindings_end(out)
    if insert_at is None:
        return
    refresh = [f'        if ({name} != null) {{ {name}.refreshAvailableItems(); }}'
               for name in binding_names]
    out[insert_at:insert_at] = refresh


def _fix_binding_field_layout(code: str) -> str:
    """Give every SRAttributeBindingField explicit layout data.

    Without GridData the small literal/module-property chooser is laid out with
    zero width - it is clickable but invisible.
    """
    out = _fix_binding_lines(code.splitlines())
    _insert_refresh_lines(out)
    return '\n'.join(out) + ('\n' if code.endswith('\n') else '')


def _write(path: Path, content: str) -> None:
    if path.suffix == '.java':
        content = _fix_binding_field_layout(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def qualified_version(version: str) -> str:
    """Return ``version`` with an Eclipse ``.qualifier`` placeholder.

    ``build.finalize_versions`` swaps the placeholder for a per-build stamp.
    Without it a rebuilt shared-resource bundle keeps the same version and p2
    silently leaves the previously installed jar in Studio.
    """
    parts = version.split(".")
    if len(parts) >= 4:
        return version
    return ".".join(parts + ["0"] * (3 - len(parts)) + ["qualifier"])


def _feature(project: Path, fid: str, label: str, version: str, provider: str, plugins: list[str]) -> None:
    entries = "\n".join(
        f'   <plugin id="{pid}" version="{version}" download-size="0" install-size="0" unpack="false"/>'
        for pid in plugins
    )
    _write(project / "feature.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<feature id="{fid}" label="{label}" version="{version}" provider-name="{provider}">
{entries}
</feature>
''')
    _write(project / "build.properties", "bin.includes = feature.xml\n")


def _manifest(path: Path, lines: list[str]) -> None:
    _write(path, "\n".join(lines) + "\n")


def _flatten_fields(fields, prefix=""):
    out = []
    for f in fields:
        name = f"{prefix}{f.name}" if not prefix else f"{prefix}{_cap(f.name)}"
        if f.type == "object" and f.fields:
            # flatten nested object into scalar attributes (recursive)
            out.extend(_flatten_fields(f.fields, prefix=name))
            continue
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: handled as containment reference in model; expose a config string in runtime
                scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
                out.append((name, scalar))
                continue
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource field '{f.name}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource field '{f.name}': unsupported array itemType '{item_type}'")
            # represent scalar array as delimited string config value
            scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
            out.append((name, scalar))
            continue
        out.append((name, f))
    return out


def _validate(resource: SharedResource) -> None:
    def _validate_field(f: Field, path: str) -> None:
        if f.type == "object":
            if not f.fields:
                raise ValueError(f"shared resource {resource.name}: object field '{path}' must declare fields")
            for child in f.fields:
                _validate_field(child, f"{path}.{child.name}")
            return
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: children must be scalar
                for child in f.fields:
                    if child.type in {"object", "array"} or child.fields:
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': array-of-objects supports scalar child fields only")
                    if child.type not in JAVA_TYPE and not (child.type == "string" and child.enum):
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': unsupported type '{child.type}'")
                return
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource {resource.name}: field '{path}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource {resource.name}: field '{path}': unsupported array itemType '{item_type}'")
            return
        if f.type not in JAVA_TYPE and not (f.type == "string" and f.enum):
            raise ValueError(
                f"shared resource {resource.name}: field '{path}' has unsupported type '{f.type}' "
                "(supported: " + ", ".join(sorted(JAVA_TYPE)) + ", object, array(scalar))")

    for f in resource.fields:
        if f.name == "sharedState":
            raise ValueError(f"shared resource {resource.name}: field name 'sharedState' is reserved "
                             "(the generated resource exposes getSharedState())")
        _validate_field(f, f.name)
