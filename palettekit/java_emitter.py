"""Typed Java source emitter.

This module is the only place in PaletteKit that knows how Java source is
spelled: string-literal escaping, indentation, import resolution, statement
terminators, member/type headers.  Generators build a small AST and render it
instead of concatenating strings and substituting ``@@PLACEHOLDER@@`` tokens.

The AST is intentionally small.  ``Raw`` exists so a file can be migrated
incrementally: anything not modelled yet is emitted verbatim (but still
indented consistently by the surrounding statement list).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

__all__ = [
    # expressions
    "Lit", "Ref", "Access", "Call", "New", "AnonClass", "Cast", "BinOp", "Not", "Ternary", "ArrayInit",
    # statements
    "Raw", "Comment", "Block", "Decl", "Assign", "If", "For", "ForC", "While", "Try", "Catch", "Return", "CallStmt",
    # members / types / files
    "Param", "Field", "Method", "TypeDecl", "Class", "Interface", "JavaFile",
    # helpers
    "INDENT", "java_escape", "java_string", "render_member", "render_statements",
]

INDENT = "    "

# A dotted Java name inside a type string (generics, arrays and wildcards are
# left untouched).  Used both to collect import candidates and to shorten them.
_TYPE_TOKEN = re.compile(r"(?<![\w$])(?:[A-Za-z_$][\w$]*\.)+[A-Za-z_$][\w$]*")

_STRING_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\b": "\\b",
    "\f": "\\f",
}


def java_escape(value: str) -> str:
    """Escape *value* for the inside of a Java string literal."""
    out = []
    for ch in str(value):
        escaped = _STRING_ESCAPES.get(ch)
        if escaped is not None:
            out.append(escaped)
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return "".join(out)


def java_string(value: str) -> str:
    """Return *value* as a Java string literal (central escaping point)."""
    return '"' + java_escape(value) + '"'


@dataclass(frozen=True)
class _Ctx:
    """Rendering context: fully-qualified type name -> short name."""

    type_names: dict[str, str] = field(default_factory=dict)

    def type(self, name: str) -> str:
        if not name or not self.type_names:
            return name
        return _TYPE_TOKEN.sub(lambda m: self.type_names.get(m.group(0), m.group(0)), name)


_EMPTY_CTX = _Ctx()


def _ctx(ctx: _Ctx | None) -> _Ctx:
    return ctx if ctx is not None else _EMPTY_CTX


def _type_names(text: str) -> set[str]:
    return {m.group(0) for m in _TYPE_TOKEN.finditer(text or "")}


def _annotation(name: str, ctx: _Ctx) -> str:
    name = name[1:] if name.startswith("@") else name
    return "@" + ctx.type(name)


# ---------------------------------------------------------------------------
# expressions
# ---------------------------------------------------------------------------


class Expr:
    def render(self, ctx: _Ctx | None = None) -> str:  # pragma: no cover - abstract
        raise NotImplementedError

    def used_types(self) -> set[str]:
        return set()


@dataclass(frozen=True)
class Lit(Expr):
    """A Java literal: ``str`` -> quoted string, ``int``, ``bool``, ``None`` -> null."""

    value: object

    def render(self, ctx: _Ctx | None = None) -> str:
        value = self.value
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        return java_string(str(value))


@dataclass(frozen=True)
class Ref(Expr):
    """A verbatim name or expression fragment (also the escape hatch for Raw exprs)."""

    name: str

    def render(self, ctx: _Ctx | None = None) -> str:
        return self.name


def _group(expr: Expr, ctx: _Ctx) -> str:
    text = expr.render(ctx)
    if isinstance(expr, (BinOp, Ternary, Cast)):
        return f"({text})"
    return text


@dataclass(frozen=True)
class Access(Expr):
    base: Expr
    member: str

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        return f"{_group(self.base, c)}.{self.member}"

    def used_types(self) -> set[str]:
        return self.base.used_types()


def _args(args: Iterable[Expr], ctx: _Ctx) -> str:
    return ", ".join(a.render(ctx) for a in args)


def _indent_continuation(text: str, pad: str) -> str:
    """Indent continuation lines of a multi-line expression to the statement's column."""
    lines = text.splitlines()
    if len(lines) <= 1:
        return text
    return "\n".join([lines[0], *(pad + line for line in lines[1:])])


@dataclass(frozen=True)
class Call(Expr):
    base: Expr | None
    method: str
    args: Sequence[Expr] = ()

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        head = f"{_group(self.base, c)}." if self.base is not None else ""
        return f"{head}{self.method}({_args(self.args, c)})"

    def used_types(self) -> set[str]:
        out = set()
        if self.base is not None:
            out |= self.base.used_types()
        for arg in self.args:
            out |= arg.used_types()
        return out


@dataclass(frozen=True)
class New(Expr):
    type: str
    args: Sequence[Expr] = ()

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        return f"new {c.type(self.type)}({_args(self.args, c)})"

    def used_types(self) -> set[str]:
        out = _type_names(self.type)
        for arg in self.args:
            out |= arg.used_types()
        return out


@dataclass(frozen=True)
class AnonClass(Expr):
    """``new Type(args) { members }`` - an anonymous subclass with a body."""

    type: str
    args: Sequence[Expr] = ()
    members: Sequence[Field | Method] = ()

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        lines = [f"new {c.type(self.type)}({_args(self.args, c)}) {{"]
        for member in self.members:
            lines.extend(member.render_lines(c, 1))
        lines.append("}")
        return "\n".join(lines)

    def used_types(self) -> set[str]:
        out = _type_names(self.type)
        for arg in self.args:
            out |= arg.used_types()
        for member in self.members:
            out |= member.used_types()
        return out


@dataclass(frozen=True)
class Cast(Expr):
    type: str
    expr: Expr

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        inner = self.expr.render(c)
        if isinstance(self.expr, (BinOp, Ternary)):
            inner = f"({inner})"
        return f"({c.type(self.type)}) {inner}"

    def used_types(self) -> set[str]:
        return _type_names(self.type) | self.expr.used_types()


@dataclass(frozen=True)
class BinOp(Expr):
    left: Expr
    op: str
    right: Expr

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        return f"{self.left.render(c)} {self.op} {self.right.render(c)}"

    def used_types(self) -> set[str]:
        return self.left.used_types() | self.right.used_types()


@dataclass(frozen=True)
class Not(Expr):
    expr: Expr

    def render(self, ctx: _Ctx | None = None) -> str:
        text = self.expr.render(_ctx(ctx))
        if isinstance(self.expr, (BinOp, Ternary)):
            return f"!({text})"
        return f"!{text}"

    def used_types(self) -> set[str]:
        return self.expr.used_types()


@dataclass(frozen=True)
class Ternary(Expr):
    cond: Expr
    a: Expr
    b: Expr

    def _part(self, expr: Expr, ctx: _Ctx) -> str:
        text = expr.render(ctx)
        return f"({text})" if isinstance(expr, Ternary) else text

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        return f"{self._part(self.cond, c)} ? {self._part(self.a, c)} : {self.b.render(c)}"

    def used_types(self) -> set[str]:
        return self.cond.used_types() | self.a.used_types() | self.b.used_types()


@dataclass(frozen=True)
class ArrayInit(Expr):
    """``new Type[] {a, b}`` (or a bare ``{a, b}`` when *type* is None)."""

    elements: Sequence[Expr] = ()
    type: str | None = None

    def render(self, ctx: _Ctx | None = None) -> str:
        c = _ctx(ctx)
        body = "{" + _args(self.elements, c) + "}"
        if self.type is None:
            return body
        return f"new {c.type(self.type)}[] {body}"

    def used_types(self) -> set[str]:
        out = _type_names(self.type) if self.type else set()
        for element in self.elements:
            out |= element.used_types()
        return out


# ---------------------------------------------------------------------------
# statements
# ---------------------------------------------------------------------------


class Stmt:
    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:  # pragma: no cover - abstract
        raise NotImplementedError

    def used_types(self) -> set[str]:
        return set()


def _body(stmts: Iterable[Stmt], ctx: _Ctx, level: int) -> list[str]:
    out: list[str] = []
    for stmt in stmts:
        out.extend(stmt.render_lines(ctx, level))
    return out


@dataclass(frozen=True)
class Raw(Stmt):
    """Verbatim Java source.

    By default every line is indented to the current level; pass
    ``indent=False`` when the snippet already carries absolute indentation
    (useful while a file is only half migrated).
    """

    code: str
    indent: bool = True

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        lines = self.code.splitlines() or [""]
        if not self.indent:
            return lines
        pad = INDENT * level
        return [pad + line if line.strip() else "" for line in lines]


@dataclass(frozen=True)
class Comment(Stmt):
    text: str

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        lines = self.text.splitlines() or [""]
        return [f"{pad}// {line}".rstrip() for line in lines]


@dataclass(frozen=True)
class Block(Stmt):
    """A braced scope, e.g. for rules that each declare their own locals."""

    body: Sequence[Stmt] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        return [f"{pad}{{"] + _body(self.body, ctx, level + 1) + [f"{pad}}}"]

    def used_types(self) -> set[str]:
        out = set()
        for stmt in self.body:
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class Decl(Stmt):
    type: str
    name: str
    init: Expr | None = None
    final: bool = False

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        text = f"{INDENT * level}{'final ' if self.final else ''}{ctx.type(self.type)} {self.name}"
        if self.init is not None:
            text += " = " + _indent_continuation(self.init.render(ctx), INDENT * level)
        return [text + ";"]

    def used_types(self) -> set[str]:
        out = _type_names(self.type)
        if self.init is not None:
            out |= self.init.used_types()
        return out


@dataclass(frozen=True)
class Assign(Stmt):
    target: Expr
    expr: Expr

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        return [f"{pad}{self.target.render(ctx)} = {_indent_continuation(self.expr.render(ctx), pad)};"]

    def used_types(self) -> set[str]:
        return self.target.used_types() | self.expr.used_types()


@dataclass(frozen=True)
class If(Stmt):
    cond: Expr
    then: Sequence[Stmt] = ()
    elifs: Sequence[tuple[Expr, Sequence[Stmt]]] = ()
    else_: Sequence[Stmt] | None = None

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [f"{pad}if ({self.cond.render(ctx)}) {{"]
        out += _body(self.then, ctx, level + 1)
        for cond, stmts in self.elifs:
            out.append(f"{pad}}} else if ({cond.render(ctx)}) {{")
            out += _body(stmts, ctx, level + 1)
        if self.else_ is not None:
            out.append(f"{pad}}} else {{")
            out += _body(self.else_, ctx, level + 1)
        out.append(f"{pad}}}")
        return out

    def used_types(self) -> set[str]:
        out = self.cond.used_types()
        for stmt in self.then:
            out |= stmt.used_types()
        for cond, stmts in self.elifs:
            out |= cond.used_types()
            for stmt in stmts:
                out |= stmt.used_types()
        for stmt in self.else_ or ():
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class For(Stmt):
    var: Decl | str
    iterable: Expr | str
    body: Sequence[Stmt] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        if isinstance(self.var, Decl):
            var = f"{ctx.type(self.var.type)} {self.var.name}"
        else:
            var = str(self.var)
        iterable = self.iterable.render(ctx) if isinstance(self.iterable, Expr) else str(self.iterable)
        out = [f"{pad}for ({var} : {iterable}) {{"]
        out += _body(self.body, ctx, level + 1)
        out.append(f"{pad}}}")
        return out

    def used_types(self) -> set[str]:
        out = set()
        if isinstance(self.var, Decl):
            out |= _type_names(self.var.type)
        if isinstance(self.iterable, Expr):
            out |= self.iterable.used_types()
        for stmt in self.body:
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class ForC(Stmt):
    """A classic ``for (init; cond; update)`` loop."""

    init: Decl | str | None = None
    cond: Expr | str | None = None
    update: str = ""
    body: Sequence[Stmt] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        if isinstance(self.init, Decl):
            init = f"{ctx.type(self.init.type)} {self.init.name}"
            if self.init.init is not None:
                init += " = " + self.init.init.render(ctx)
        else:
            init = str(self.init or "")
        cond = self.cond.render(ctx) if isinstance(self.cond, Expr) else str(self.cond or "")
        out = [f"{pad}for ({init}; {cond}; {self.update}) {{"]
        out += _body(self.body, ctx, level + 1)
        out.append(f"{pad}}}")
        return out

    def used_types(self) -> set[str]:
        out = set()
        if isinstance(self.init, Decl):
            out |= self.init.used_types()
        if isinstance(self.cond, Expr):
            out |= self.cond.used_types()
        for stmt in self.body:
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class While(Stmt):
    cond: Expr
    body: Sequence[Stmt] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [f"{pad}while ({self.cond.render(ctx)}) {{"]
        out += _body(self.body, ctx, level + 1)
        out.append(f"{pad}}}")
        return out

    def used_types(self) -> set[str]:
        out = self.cond.used_types()
        for stmt in self.body:
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class Catch:
    param: str
    body: Sequence[Stmt] = ()

    def used_types(self) -> set[str]:
        out = _type_names(self.param)
        for stmt in self.body:
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class Try(Stmt):
    body: Sequence[Stmt] = ()
    catches: Sequence[Catch | tuple[str, Sequence[Stmt]]] = ()
    finally_: Sequence[Stmt] | None = None

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [f"{pad}try {{"]
        out += _body(self.body, ctx, level + 1)
        for catch in self.catches:
            if isinstance(catch, Catch):
                param, stmts = catch.param, catch.body
            else:
                param, stmts = catch
            out.append(f"{pad}}} catch ({param}) {{")
            out += _body(stmts, ctx, level + 1)
        if self.finally_ is not None:
            out.append(f"{pad}}} finally {{")
            out += _body(self.finally_, ctx, level + 1)
        out.append(f"{pad}}}")
        return out

    def used_types(self) -> set[str]:
        out = set()
        for stmt in self.body:
            out |= stmt.used_types()
        for catch in self.catches:
            if isinstance(catch, Catch):
                out |= catch.used_types()
            else:
                out |= _type_names(catch[0])
                for stmt in catch[1]:
                    out |= stmt.used_types()
        for stmt in self.finally_ or ():
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class Return(Stmt):
    expr: Expr | None = None

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        if self.expr is None:
            return [f"{pad}return;"]
        return [f"{pad}return {_indent_continuation(self.expr.render(ctx), pad)};"]

    def used_types(self) -> set[str]:
        return self.expr.used_types() if self.expr is not None else set()


@dataclass(frozen=True)
class CallStmt(Stmt):
    expr: Expr

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        return [f"{pad}{_indent_continuation(self.expr.render(ctx), pad)};"]

    def used_types(self) -> set[str]:
        return self.expr.used_types()


def render_statements(stmts: Iterable[Stmt], level: int = 0) -> str:
    """Render a statement list on its own (for snippets embedded in templates)."""
    return "\n".join(_body(stmts, _EMPTY_CTX, level))


def render_member(member: Field | Method, level: int = 0) -> str:
    """Render a single field/method on its own (for snippets embedded in templates)."""
    return "\n".join(member.render_lines(_EMPTY_CTX, level))


# ---------------------------------------------------------------------------
# members, types and files
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Param:
    type: str
    name: str
    final: bool = False

    def render(self, ctx: _Ctx) -> str:
        prefix = "final " if self.final else ""
        return f"{prefix}{ctx.type(self.type)} {self.name}"

    def used_types(self) -> set[str]:
        return _type_names(self.type)


def _param(param: Param | tuple[str, str] | str, ctx: _Ctx) -> str:
    if isinstance(param, Param):
        return param.render(ctx)
    if isinstance(param, tuple):
        return f"{ctx.type(param[0])} {param[1]}"
    return str(param)


def _param_types(param: Param | tuple[str, str] | str) -> set[str]:
    if isinstance(param, Param):
        return param.used_types()
    if isinstance(param, tuple):
        return _type_names(param[0])
    return set()


@dataclass(frozen=True)
class Field:
    type: str
    name: str
    init: Expr | None = None
    modifiers: Sequence[str] = ()
    annotations: Sequence[str] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [pad + _annotation(a, ctx) for a in self.annotations]
        head = " ".join((*self.modifiers, ctx.type(self.type), self.name))
        if self.init is not None:
            head += " = " + self.init.render(ctx)
        out.append(pad + head + ";")
        return out

    def used_types(self) -> set[str]:
        out = _type_names(self.type)
        out |= {a.lstrip("@") for a in self.annotations if "." in a}
        if self.init is not None:
            out |= self.init.used_types()
        return out


@dataclass(frozen=True)
class Method:
    ret: str | None
    name: str
    params: Sequence[Param | tuple[str, str] | str] = ()
    body: Sequence[Stmt] | None = None
    modifiers: Sequence[str] = ()
    annotations: Sequence[str] = ()
    throws: Sequence[str] = ()

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [pad + _annotation(a, ctx) for a in self.annotations]
        parts = list(self.modifiers)
        if self.ret is not None:
            parts.append(ctx.type(self.ret))
        parts.append(self.name)
        signature = " ".join(parts) + "(" + ", ".join(_param(p, ctx) for p in self.params) + ")"
        if self.throws:
            signature += " throws " + ", ".join(ctx.type(t) for t in self.throws)
        if self.body is None:
            out.append(pad + signature + ";")
            return out
        out.append(pad + signature + " {")
        out += _body(self.body, ctx, level + 1)
        out.append(pad + "}")
        return out

    def used_types(self) -> set[str]:
        out = _type_names(self.ret) if self.ret else set()
        out |= {a.lstrip("@") for a in self.annotations if "." in a}
        for param in self.params:
            out |= _param_types(param)
        for thrown in self.throws:
            out |= _type_names(thrown)
        for stmt in self.body or ():
            out |= stmt.used_types()
        return out


@dataclass(frozen=True)
class TypeDecl:
    name: str
    # Raw is the verbatim-source escape hatch: it renders member lines too.
    members: Sequence[Field | Method | TypeDecl | Raw] = ()
    kind: str = "class"  # "class" | "interface"
    modifiers: Sequence[str] = ("public",)
    extends: str | None = None
    implements: Sequence[str] = ()
    annotations: Sequence[str] = ()
    doc: str | None = None

    def render_lines(self, ctx: _Ctx, level: int) -> list[str]:
        pad = INDENT * level
        out = [pad + _annotation(a, ctx) for a in self.annotations]
        if self.doc:
            out.append(pad + "/**")
            out.extend((pad + " * " + line).rstrip() for line in self.doc.splitlines())
            out.append(pad + " */")
        header = " ".join((*self.modifiers, self.kind, self.name))
        if self.extends:
            header += f" extends {ctx.type(self.extends)}"
        if self.implements and self.kind != "interface":
            header += " implements " + ", ".join(ctx.type(i) for i in self.implements)
        out.append(pad + header + " {")
        previous = None
        for member in self.members:
            if previous is not None and (not isinstance(previous, Field) or not isinstance(member, Field)):
                out.append("")
            out += member.render_lines(ctx, level + 1)
            previous = member
        out.append(pad + "}")
        return out

    def used_types(self) -> set[str]:
        out = {a.lstrip("@") for a in self.annotations if "." in a}
        if self.extends:
            out |= _type_names(self.extends)
        for interface in self.implements:
            out |= _type_names(interface)
        for member in self.members:
            out |= member.used_types()
        return out


def Class(name: str, members: Iterable[Field | Method | TypeDecl | Raw] = (), **kwargs) -> TypeDecl:
    return TypeDecl(name=name, members=tuple(members), kind="class", **kwargs)


def Interface(name: str, members: Iterable[Field | Method | TypeDecl | Raw] = (), **kwargs) -> TypeDecl:
    kwargs.pop("implements", None)
    return TypeDecl(name=name, members=tuple(members), kind="interface", **kwargs)


@dataclass(frozen=True)
class JavaFile:
    package: str | None = None
    types: Sequence[TypeDecl] = ()
    imports: Sequence[str] = ()
    header: str | None = None
    auto_imports: bool = True

    def _resolve_imports(self) -> tuple[list[str], dict[str, str]]:
        explicit = list(dict.fromkeys(self.imports))
        if not self.auto_imports:
            mapping = {
                imp: imp.rsplit(".", 1)[-1]
                for imp in explicit
                if not imp.endswith(".*")
            }
            return explicit, mapping

        used: set[str] = set()
        for type_decl in self.types:
            used |= type_decl.used_types()

        explicit_by_simple: dict[str, str] = {}
        for imp in explicit:
            if imp.endswith(".*"):
                continue
            explicit_by_simple.setdefault(imp.rsplit(".", 1)[-1], imp)

        candidates: dict[str, set[str]] = {}
        for fq in used:
            if "." not in fq or fq.startswith("java.lang."):
                continue
            candidates.setdefault(fq.rsplit(".", 1)[-1], set()).add(fq)

        imports = set(explicit)
        import_mapping: dict[str, str] = {}
        for imp in explicit:
            if not imp.endswith(".*"):
                import_mapping[imp] = imp.rsplit(".", 1)[-1]
        for simple, names in candidates.items():
            if simple in explicit_by_simple:
                continue
            if len(names) == 1:
                fq = next(iter(names))
                import_mapping[fq] = simple
                imports.add(fq)
        return sorted(imports), import_mapping

    def render(self) -> str:
        imports, mapping = self._resolve_imports()
        ctx = _Ctx(mapping)
        blocks: list[str] = []
        if self.header:
            blocks.append(self.header.rstrip("\n"))
        if self.package:
            blocks.append(f"package {self.package};")
        if imports:
            blocks.append("\n".join(f"import {imp};" for imp in imports))
        for type_decl in self.types:
            blocks.append("\n".join(type_decl.render_lines(ctx, 0)))
        if not blocks:
            return ""
        return "\n\n".join(blocks) + "\n"
