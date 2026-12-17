"""Render the palette template tree from a descriptor."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from . import fsutil
from .descriptor import Descriptor
from .icons import write_icon_variants
from .java_emitter import (
    Access,
    ArrayInit,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Comment,
    Decl,
    If,
    Lit,
    Raw,
    Ref,
    java_escape,
    render_statements,
)
from .render_model import RenderModel, as_render_model
from .schema import generate_activity_xsd

PLACEHOLDER = re.compile(r"@@[A-Z0-9_]+@@")
TEMPLATE_ROOT = Path(__file__).resolve().parent / "templates" / "palette"
BINARY_EXT = {".png", ".gif", ".jpg", ".jpeg", ".jar", ".zip", ".class", ".ico"}
# Input/Output Editor tabs only exist in dynamic schema mode.
_DYNAMIC_ONLY_TEMPLATES = (
    "InputEditorSection", "OutputEditorSection", "SchemaEditorTree", "SchemaCreationStrategy",
)
# The Advanced tab only exists when the activity declares advanced properties;
# registering it anyway shows an empty tab in BW Studio.
_ADVANCED_ONLY_TEMPLATE = "AdvancedSection"


def context_for(rm: RenderModel | Descriptor) -> dict[str, str]:
    rm = as_render_model(rm)
    a = rm.activity
    p = rm.palette
    # Templates naming the representative property need a model property;
    # a button (no EMF feature) can never be that property.
    prop = next((q for q in a.general_properties if not _is_button_property(q)),
                a.property)
    ctx = {
        "BASE_PACKAGE": p.package,
        "BASE_PACKAGE_PATH": p.package.replace(".", "/"),
        "PALETTE_NAME": p.name,
        "PALETTE_LOWER": p.name.lower(),
        "PALETTE_UPPER": p.name.upper(),
        "PALETTE_DISPLAY_NAME": p.display_name,
        "ACTIVITY_NAME": a.name,
        "ACTIVITY_LOWER": a.name.lower(),
        "ACTIVITY_UPPER": a.name.upper(),
        "ACTIVITY_DESCRIPTION": a.description,
        "NS_URI": p.namespace,
        "VERSION": p.version,
        "PROVIDER": p.provider,
        "PROPERTY_NAME": prop.name,
        "PROPERTY_NAME_CAMEL": prop.name[:1].upper() + prop.name[1:],
        "PROPERTY_NAME_UPPER": prop.name.upper(),
        "PROPERTY_LABEL": prop.label,
        "PROPERTY_DEFAULT": prop.default,
        "PROPERTY_TOOLTIP": prop.tooltip,
        "ACTIVITY_KIND": a.kind,
        "RUNTIME_CLASS_NAME": {
            "sync": f"{a.name}SynchronousActivity",
            "async": f"{a.name}AsynchronousActivity",
            "starter": f"{a.name}EventSource",
            "signalin": f"{a.name}EventSource",
        }[a.kind],
        "ACTIVITY_TYPE": {"starter": "Starter", "signalin": "Signalin"}.get(a.kind, "Standard"),
        "ACTIVITY_TYPE_ECORE": {"sync": "Synchronous", "async": "Asynchronous", "starter": "Process Starter", "signalin": "Signal-In"}.get(a.kind, "Synchronous"),
        "EVENT_SOURCE_ATTRS": (
            'isEventSource="true"\n            canCreateInstance="true"'
            if a.kind == "starter"
            else ""
        ),
        "HAS_INPUT": "false" if a.is_event_source else "true",
        "HAS_OUTPUT": "true",
        "ADVANCED_DEFAULTS": _advanced_defaults(a),
        "ADVANCED_PROPERTY_SECTION": _advanced_property_section(a, p),
        "VALIDATOR_PROPERTY_BLOCK": _validator_property_block(a, p.name),
        # Event sources (starter, signal-in) are validated by BW's
        # ReceiveEventValidator, which casts the model's validator to
        # EventSourceConfigurationValidator; plain activities use
        # ActivityConfigurationValidator (see BW's own file palette:
        # FilePollerValidator vs ReadFileValidator).
        "VALIDATOR_INTERFACE": (
            "EventSourceConfigurationValidator" if a.is_event_source
            else "ActivityConfigurationValidator"),
        "VALIDATOR_METHOD": (
            "validateBWEventSourceConfiguration" if a.is_event_source
            else "validateBWActivityConfiguration"),
        "VALIDATOR_CONTEXT": (
            "EventSourceValidationContext" if a.is_event_source
            else "ActivityValidationContext"),
        "VALIDATOR_MODEL_GETTER": (
            "getEventSourceConfigurationModel" if a.is_event_source
            else "getActivityConfigurationModel"),
        "MODEL_HELPER_DEFAULTS": _model_helper_defaults(a),
        "RUNTIME_PROPERTY_GETTER": _runtime_property_getter(a),
        "ACTIVITY_LITERAL": _literal(a.name),
        "PROPERTY_LITERAL": f"{_literal(a.name)}__{_literal(prop.name)}",
    }
    _resource_snippets(ctx, a)
    from .generator_sections import section_code
    general = section_code(rm, a.general_properties)
    advanced = section_code(rm, a.advanced_properties)
    ctx["GENERAL_QNAME_DECLS"] = general["qnames"]
    ctx["GENERAL_FIELD_DECL"] = general["decl"]
    ctx["GENERAL_FIELD_BIND"] = general["bind"]
    ctx["GENERAL_FIELD_CREATE"] = general["create"]
    ctx["GENERAL_HELPERS"] = general["helpers"]
    ctx["ADVANCED_QNAME_DECLS"] = advanced["qnames"]
    ctx["ADVANCED_FIELD_DECL"] = advanced["decl"]
    ctx["ADVANCED_FIELD_BIND"] = advanced["bind"]
    ctx["ADVANCED_FIELD_CREATE"] = advanced["create"]
    ctx["ADVANCED_HELPERS"] = advanced["helpers"]
    editor_sections = ""
    if a.schema == "dynamic":
        fragment = (TEMPLATE_ROOT.parent / "common" / "input-output-editor-sections.xml").read_text()
        editor_sections = _subst(fragment, ctx).rstrip("\n")
    ctx["INPUT_OUTPUT_EDITOR_SECTIONS"] = editor_sections
    from .custom_tabs import custom_property_sections, custom_property_tabs, custom_tab_labels
    custom_sections = custom_property_sections(rm)
    if custom_sections and editor_sections:
        custom_sections += "\n"
    ctx["CUSTOM_TAB_SECTIONS"] = custom_sections
    ctx["CUSTOM_TAB_TABS"] = custom_property_tabs(rm)
    ctx["CUSTOM_TAB_LABELS"] = custom_tab_labels(rm)
    return ctx


def _resource_snippets(ctx: dict[str, str], a) -> None:
    # compatibility defaults; per-section generation is primary
    ctx.setdefault("FIELD_DECL", "")
    ctx.setdefault("FIELD_BIND", "")
    ctx.setdefault("FIELD_CREATE", "")
    ctx.setdefault("RESOURCE_FIELD", "")


def _literal(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _xml_escape(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _properties_escape(value: str) -> str:
    # Keep .properties values on one line and avoid accidental key/value breaks.
    out = value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    out = out.replace("=", "\\=").replace(":", "\\:")
    if out.startswith(" "):
        out = "\\ " + out[1:]
    return out


def _advanced_defaults(a) -> str:
    # Buttons are not model properties, so they contribute no default line.
    lines = [f"{p.name}={p.default}" for p in a.advanced_properties
             if not _is_button_property(p)]
    return Lit("\n".join(lines)).render() if lines else Lit(None).render()


def _advanced_property_section(a, p) -> str:
    """``plugin.xml`` Advanced ``propertySection``, or "" when there is none.

    The trailing newline separates it from a following custom-tab or
    Input/Output Editor section (the template line adds the final one).
    """
    if not a.advanced_properties:
        return ""
    cls = _xml_escape(
        f"{p.package}.palette.{p.name.lower()}.design.{a.name.lower()}."
        f"{a.name}AdvancedSection")
    section_id = _xml_escape(f"bw.{p.name.lower()}.{a.name.lower()}.advanced")
    lines = [
        "         <propertySection",
        f'               class="{cls}"',
        f'               filter="{cls}"',
        f'               id="{section_id}"',
        '               tab="tibco.bw.activity.property.tab.advanced">',
        "         </propertySection>",
    ]
    return "\n".join(lines) + "\n"


def _is_table_property(prop) -> bool:
    return str(getattr(prop, "control", None) or "").strip().lower() == "table"


def _is_button_property(prop) -> bool:
    return str(getattr(prop, "control", None) or "").strip().lower() == "button"


def _is_non_model_property(prop) -> bool:
    """Table (row list) and button (no attribute) properties have no getter."""
    return _is_table_property(prop) or _is_button_property(prop)


def _model_helper_defaults(a) -> str:
    # Table properties have no String setter (their model value is the row
    # list); rows start empty, so they contribute no default line. Buttons
    # have no model attribute at all.
    props = [p for p in a.general_properties if not _is_non_model_property(p)]
    if not props:
        return render_statements([Comment("no properties declared")], level=2)
    return render_statements(
        [CallStmt(Call(Ref("activity"), f"set{_cap(p.name)}", [Lit(p.default)])) for p in props],
        level=2,
    )


def _runtime_property_getter(a) -> str:
    props = [p for p in a.general_properties if not _is_non_model_property(p)]
    if not props:
        return Lit(None).render()
    return Call(Ref("activityConfig"), f"get{_cap(props[0].name)}", []).render()


def _validator_property_block(a, palette_name: str) -> str:
    """Required-property checks for the validator; a TODO when none exist."""
    # Table properties hold a row list, not a String, and buttons hold no
    # value at all: neither gets a required-value check.
    props = [p for p in a.general_properties if not _is_non_model_property(p)]
    if not props:
        return render_statements(
            [Comment("no general properties declared - add validation in begin-custom-code")],
            level=2,
        )
    stmts = []
    for prop in props:
        camel = _cap(prop.name)
        modul = f"{camel}Modul"
        stmts += [
            Decl("String", modul, Call(Ref("context"), "getAttributeBindingPropertyName", [Lit(camel)])),
            If(
                BinOp(BinOp(Ref(modul), "==", Lit(None)), "||",
                      Call(Ref('""'), "equals", [Ref(modul)])),
                then=(
                    Decl("String", camel, Call(Ref("model"), f"get{camel}", [])),
                    If(
                        BinOp(BinOp(Ref(camel), "==", Lit(None)), "||",
                              Call(Ref('""'), "equals", [Ref(camel)])),
                        then=(
                            Decl("String", "message", Lit("")),
                            Raw("//$NON-NLS-1$"),
                            Assign(Ref("message"), Call(Ref("NLS"), "bind", [
                                Ref("Messages.PALETTE_PARAMETER_VALUE_INVALID"),
                                ArrayInit((Lit(prop.label),), type="String"),
                            ])),
                            CallStmt(Call(Ref("context"), "createError", [
                                Ref("message"),
                                Lit(None),
                                Ref("MessageCode.PARAMETER_NOT_SPECIFIED"),
                                Call(Access(Ref(f"{palette_name}Package"), "eINSTANCE"),
                                     f"get{a.name}_{camel}", []),
                            ])),
                        ),
                    ),
                ),
            ),
        ]
    return render_statements(stmts, level=2)






def _escape_for_suffix(value: str, suffix: str) -> str:
    if suffix == ".java":
        # Java templates embed values inside string literals.
        return java_escape(value)
    if suffix in {".xml", ".ecore", ".genmodel", ".xsd", ".product", ".target"}:
        return _xml_escape(value)
    if suffix == ".mf":
        # MANIFEST.MF is line-oriented; keep values single-line and safe.
        return value.replace("\r", " ").replace("\n", " ")
    if suffix == ".properties":
        return _properties_escape(value)
    return value


_TEXT_KEYS = {
    "PALETTE_DISPLAY_NAME", "ACTIVITY_DESCRIPTION", "PROVIDER",
    "PROPERTY_LABEL", "PROPERTY_DEFAULT", "PROPERTY_TOOLTIP",
}


def _subst(text: str, ctx: dict[str, str], *, suffix: str = "") -> str:
    def repl(m: re.Match[str]) -> str:
        key = m.group(0)[2:-2]
        if key not in ctx:
            raise KeyError(f"unknown template placeholder {m.group(0)}")
        value = ctx[key]
        if key in _TEXT_KEYS:
            value = _escape_for_suffix(value, suffix.lower())
        return value

    return PLACEHOLDER.sub(repl, text)


def _subst_path(path: Path, ctx: dict[str, str]) -> Path:
    return Path(*[_subst(part, ctx) for part in path.parts])


def _package_of(java_file: Path, ctx: dict[str, str] | None = None) -> str | None:
    try:
        text = java_file.read_text(errors="ignore")
    except OSError:
        return None
    if ctx:
        text = _subst(text, ctx, suffix=".java")
    m = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.MULTILINE)
    return m.group(1) if m else None


def _project_and_rel(rel: Path) -> tuple[str, Path]:
    parts = rel.parts
    for marker in ("plugins", "features"):
        if marker in parts:
            i = parts.index(marker)
            return parts[i + 1], Path(*parts[i + 2 :])
    raise ValueError(f"template path is not inside a plugins/features project: {rel}")


def _generate_icons(out_dir: Path, ctx: dict[str, str]) -> None:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return  # PIL is optional: keep the template icons unchanged
    color = (0, 112, 168, 255)
    for path in out_dir.rglob("*.png"):
        size = None
        for s in (16, 32, 48):
            if f"_{s}x{s}" in path.name:
                size = s
                break
        if size is None:
            continue
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle(
            [0, 0, size - 1, size - 1], radius=max(2, size // 5), fill=color
        )
        letter = "D"
        if ctx["ACTIVITY_LOWER"] in path.name:
            letter = ctx["ACTIVITY_NAME"][:1].upper()
        try:
            font: ImageFont.FreeTypeFont | ImageFont.ImageFont = ImageFont.truetype(
                "Helvetica.ttc", max(8, int(size * 0.62)))
        except OSError:
            font = ImageFont.load_default()  # named font unavailable on this system
        box = draw.textbbox((0, 0), letter, font=font)
        draw.text(
            ((size - (box[2] - box[0])) / 2 - box[0], (size - (box[3] - box[1])) / 2 - box[1]),
            letter,
            fill=(255, 255, 255, 255),
            font=font,
        )
        img.save(path)


def _apply_palette_icon(rm: RenderModel, out_dir: Path) -> None:
    icon = getattr(rm.palette, "icon", None)
    if not icon:
        return
    lower = rm.palette.name.lower()
    design = out_dir / f"{rm.palette.package}.palette.{lower}.design"
    targets = [(size, design / "icons" / f"obj{size}" / f"{lower}_{size}x{size}.png")
               for size in (16, 32)]
    write_icon_variants(Path(icon), targets, label="palette.icon")


def _apply_activity_icon(rm: RenderModel, out_dir: Path) -> None:
    icon = getattr(rm.activity, "icon", None)
    if not icon:
        return
    palette_lower = rm.palette.name.lower()
    activity_lower = rm.activity.name.lower()
    model = out_dir / f"{rm.palette.package}.palette.{palette_lower}.model"
    targets = [(size, model / "icons" / f"obj{size}"
                / f"{palette_lower}_{activity_lower}_{size}x{size}.png")
               for size in (16, 32, 48)]
    write_icon_variants(Path(icon), targets, label=f"activity {rm.activity.name}.icon")


def _apply_descriptor_icons(rm: RenderModel, out_dir: Path) -> None:
    """Replace the generated placeholder icons with descriptor icons, if any."""
    _apply_palette_icon(rm, out_dir)
    _apply_activity_icon(rm, out_dir)


def _write_model_files(rm: RenderModel | Descriptor, out_dir: Path) -> None:
    from .generator_model import write_model_files
    return write_model_files(rm, out_dir)

def _resource_runtime_ctx(rm: RenderModel | Descriptor) -> dict[str, str]:
    from .generator_sections import resource_runtime_ctx
    return resource_runtime_ctx(rm)


_PACKAGE_LINE = re.compile(r"^(\s*)package\s+[\w.]+\s*;", re.MULTILINE)


def logic_dir_for(rm: RenderModel) -> Path | None:
    """The ``logic/`` folder next to the descriptor, or None for in-memory descriptors."""
    return Path(rm.source).resolve().parent / "logic" if rm.source else None


# File names owned by an activity (its own user class); every other .java under
# logic/ is a helper that is copied into the runtime bundle.
_ACTIVITY_CLASS_FILE = re.compile(r"(SynchronousActivity|AsynchronousActivity|EventSource)\.java$")


def orphan_logic_files(descriptor) -> list[Path]:
    """Activity classes under ``logic/`` that no activity in the descriptor owns.

    Renaming or removing an activity leaves its user-owned file behind (it is never
    deleted), and that file is silently ignored. The ``init`` scaffold's ``Hello``
    activity is the usual case.
    """
    source = getattr(descriptor, "source", None)
    if not source:
        return []
    logic = Path(source).resolve().parent / "logic"
    if not logic.is_dir():
        return []
    names = {a.name for a in descriptor.activities}
    orphans = []
    for path in sorted(logic.glob("*.java")):
        match = _ACTIVITY_CLASS_FILE.search(path.name)
        if match and path.name[: match.start()] not in names:
            orphans.append(path)
    return orphans


def warn_orphan_logic(descriptor) -> None:
    for path in orphan_logic_files(descriptor):
        print(f"[palettekit] WARNING: {path} belongs to no activity in palette.yaml; it is ignored "
              "(delete it if the activity was renamed or removed)")


def _normalise_user_text(text: str, rm: RenderModel, runtime_pkg: str, helper_pkg: str | None = None) -> str:
    """Keep a user file compiling after the palette/package was renamed.

    Rewrites the ``package`` line and, for the activity class, the import of the
    EMF config type and the ``<PALETTE>Constants`` name, which all derive from
    the descriptor and which the author is told not to maintain.
    """
    from .runtime_templates import _constants, _model_type, _shared_resource

    pkg = helper_pkg or runtime_pkg
    if _PACKAGE_LINE.search(text):
        text = _PACKAGE_LINE.sub(lambda m: f"{m.group(1)}package {pkg};", text, count=1)
    else:
        text = f"package {pkg};\n\n{text}"
    act = re.escape(rm.activity.name)
    text = re.sub(rf"^(\s*)import\s+[\w.]+\.model\.[\w.]+\.{act}\s*;",
                  lambda m: f"{m.group(1)}import {_model_type(rm)};", text, flags=re.MULTILINE)
    bound = _shared_resource(rm)
    if bound is not None:
        cls = re.escape(bound[0].rsplit(".", 1)[-1])
        text = re.sub(rf"^(\s*)import\s+[\w.]+\.sharedresource\.\w+\.runtime\.{cls}\s*;",
                      lambda m: f"{m.group(1)}import {bound[0]};", text, flags=re.MULTILINE)
    return re.sub(r"(\bimplements\s+)[A-Z0-9_]+Constants\b", lambda m: m.group(1) + _constants(rm), text)


def _copy_logic_helpers(rm: RenderModel, runtime_pkg: str, source_root: Path) -> None:
    """Copy helper classes from ``logic/`` (any depth) into the runtime bundle.

    A helper in ``logic/util/`` lands in the ``util`` sub-package. The palette
    has one runtime bundle, but each activity keeps its own Java package, so
    every helper is copied into each of them; keep helpers independent of
    activity-specific types.
    """
    logic = logic_dir_for(rm)
    if logic is None or not logic.is_dir():
        return
    for path in sorted(logic.rglob("*.java")):
        if path.relative_to(logic).parts[0] == "test":
            continue  # logic/test holds JUnit tests, compiled only by test --unit
        if _ACTIVITY_CLASS_FILE.search(path.name):
            continue
        if path.relative_to(logic).parts[:1] == ("design",):
            continue  # hand-written custom-tab sections belong to the design bundle
        pkg = ".".join((runtime_pkg, *path.relative_to(logic).parent.parts))
        text = _normalise_user_text(path.read_text(encoding="utf-8", errors="surrogateescape"),
                                    rm, runtime_pkg, helper_pkg=pkg)
        dest = source_root.joinpath(*pkg.split("."))
        dest.mkdir(parents=True, exist_ok=True)
        (dest / path.name).write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")


def _user_owned_text(source, rm: RenderModel, runtime_pkg: str) -> str:
    """Source text of a user-owned class: the author's file, else a fresh stub.

    The stub is created once under ``logic/`` and never rewritten, so
    regenerating or rebuilding cannot lose the author's code.  The ``package``
    line of an existing file is normalised so moving a palette or renaming it
    does not break the build.
    """
    logic = logic_dir_for(rm)
    if logic is None:
        return source.render()
    path = logic / source.filename
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        return _normalise_user_text(text, rm, runtime_pkg)
    text = source.render()
    logic.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
    print(f"[palettekit] created {path} - this file is yours; it is never overwritten")
    return text


def _design_stub_text(rm: RenderModel, tab) -> str:
    """Source text of a hand-written custom-tab section (design analogue).

    The stub lives once under ``logic/design/`` and is never rewritten; the
    copy compiled into the design bundle has its ``package`` line (and the
    model imports, which derive from the descriptor) kept in sync.
    """
    from .custom_tabs import design_package, render_custom_section_stub, section_class_name

    logic = logic_dir_for(rm)
    if logic is None:
        return render_custom_section_stub(rm, tab)
    path = logic / "design" / f"{section_class_name(rm.activity.name, tab.name)}.java"
    pkg = design_package(rm)
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        text = _normalise_user_text(text, rm, pkg, helper_pkg=pkg)
        palette_lower = rm.palette.name.lower()
        package_type = (f"{rm.palette.package}.palette.{palette_lower}.model."
                        f"{palette_lower}.{rm.palette.name}Package")
        return re.sub(r"^(\s*)import\s+[\w.]+\.model\.[\w.]+Package\s*;",
                      lambda m: f"{m.group(1)}import {package_type};",
                      text, flags=re.MULTILINE)
    text = render_custom_section_stub(rm, tab)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
    print(f"[palettekit] created {path} - this file is yours; it is never overwritten")
    return text


def _button_handler_stub_text(rm: RenderModel, prop) -> str:
    """Source text of a button click handler (design analogue of a tab stub).

    The stub lives once under ``logic/design/`` and is never rewritten; the
    copy compiled into the design bundle has its ``package`` line (and the
    model import, which derives from the descriptor) kept in sync.
    """
    from .custom_tabs import design_package
    from .property_buttons import handler_class_name, render_button_handler_stub

    logic = logic_dir_for(rm)
    if logic is None:
        return render_button_handler_stub(rm, prop)
    name = f"{handler_class_name(rm.activity.name, prop.name)}.java"
    path = logic / "design" / name
    pkg = design_package(rm)
    if path.is_file():
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        return _normalise_user_text(text, rm, pkg, helper_pkg=pkg)
    text = render_button_handler_stub(rm, prop)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
    print(f"[palettekit] created {path} - this file is yours; it is never overwritten")
    return text


def _write_button_handlers(rm: RenderModel, out_dir: Path) -> None:
    """Copy each user-owned button handler into the design bundle."""
    from .custom_tabs import design_package
    from .property_buttons import button_properties, handler_class_name

    props = button_properties(rm.activity)
    if not props:
        return
    palette = rm.palette
    project = out_dir / f"{palette.package}.palette.{palette.name.lower()}.design"
    pkg = design_package(rm)
    target_dir = (project / "src").joinpath(*pkg.split("."))
    target_dir.mkdir(parents=True, exist_ok=True)
    for prop in props:
        text = _button_handler_stub_text(rm, prop)
        name = f"{handler_class_name(rm.activity.name, prop.name)}.java"
        (target_dir / name).write_text(
            text, encoding="utf-8", errors="surrogateescape", newline="\n")


def _write_custom_tab_sections(rm: RenderModel, out_dir: Path) -> None:
    """Copy each hand-written custom-tab section into the design bundle."""
    if not rm.activity.custom_tabs:
        return
    from .custom_tabs import design_package, section_class_name

    palette = rm.palette
    project = out_dir / f"{palette.package}.palette.{palette.name.lower()}.design"
    pkg = design_package(rm)
    target_dir = (project / "src").joinpath(*pkg.split("."))
    target_dir.mkdir(parents=True, exist_ok=True)
    for tab in rm.activity.custom_tabs:
        text = _design_stub_text(rm, tab)
        name = f"{section_class_name(rm.activity.name, tab.name)}.java"
        (target_dir / name).write_text(
            text, encoding="utf-8", errors="surrogateescape", newline="\n")


def _prepare_out_dir(out_dir: str | Path) -> Path:
    out = Path(out_dir)
    if out.exists():
        fsutil.rmtree(out)
    out.mkdir(parents=True)
    return out


def _skip_template(rm: RenderModel, name: str) -> bool:
    """Whether a conditional template (editor / Advanced) does not apply."""
    if rm.activity.schema != "dynamic" and any(
            marker in name for marker in _DYNAMIC_ONLY_TEMPLATES):
        return True
    return not rm.activity.advanced_properties and _ADVANCED_ONLY_TEMPLATE in name


def _collect_template_files(rm: RenderModel, template_root: Path, out_dir: Path,
                            ctx: dict[str, str]) -> list[tuple[Path, Path]]:
    staged: list[tuple[Path, Path]] = []
    for dirpath, _dirnames, filenames in os.walk(template_root):
        for name in filenames:
            if _skip_template(rm, name):
                continue
            src = Path(dirpath) / name
            rel = src.relative_to(template_root)
            rendered_rel = _subst_path(rel, ctx)
            project, inner = _project_and_rel(rendered_rel)
            staged.append((src, out_dir / project / inner))
    return staged


def _source_root_of(parts: tuple[str, ...]) -> str | None:
    for candidate in ("src", "src-custom"):
        if candidate in parts:
            return candidate
    return None


def _write_java_template(src: Path, dest: Path, project_dir: Path, source_root: str,
                         ctx: dict[str, str]) -> None:
    text = _subst(src.read_text(errors="surrogateescape"), ctx, suffix=src.suffix)
    m = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.MULTILINE)
    pkg = m.group(1) if m else ""
    target = project_dir / source_root
    if pkg:
        target = target.joinpath(*pkg.split("."))
    target.mkdir(parents=True, exist_ok=True)
    (target / dest.name).write_text(text, errors="surrogateescape")


def _write_sibling_resource(src: Path, dest: Path, project_dir: Path, source_root: str,
                            ctx: dict[str, str]) -> bool:
    """Write a non-Java source-folder resource beside a Java sibling's package."""
    pkg = None
    for sibling in sorted(src.parent.glob("*.java")):
        pkg = _package_of(sibling, ctx)
        if pkg:
            break
    if not pkg:
        return False
    target = (project_dir / source_root).joinpath(*pkg.split("."))
    target.mkdir(parents=True, exist_ok=True)
    data = src.read_bytes()
    if src.suffix.lower() not in BINARY_EXT:
        data = _subst(data.decode("utf-8", errors="surrogateescape"), ctx,
                      suffix=src.suffix).encode("utf-8", errors="surrogateescape")
    (target / dest.name).write_bytes(data)
    return True


def _write_plain_template(src: Path, dest: Path, project_dir: Path,
                          ctx: dict[str, str]) -> None:
    project_dir.mkdir(parents=True, exist_ok=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() in BINARY_EXT:
        shutil.copyfile(src, dest)
    else:
        text = src.read_text(errors="surrogateescape")
        dest.write_text(_subst(text, ctx, suffix=dest.suffix), errors="surrogateescape")


def _write_template_file(src: Path, dest: Path, out_dir: Path,
                         ctx: dict[str, str]) -> None:
    if not src.exists():
        return
    # Find the project root (the ancestor that is a direct child of out_dir).
    rel_parts = dest.relative_to(out_dir).parts
    project = rel_parts[0]
    inner = Path(*rel_parts[1:])
    project_dir = out_dir / project
    # Figure out the destination package for resources that live in a source folder
    # by looking at a Java sibling in the same template directory.
    source_root = _source_root_of(inner.parts)
    if source_root and src.suffix.lower() not in BINARY_EXT:
        if src.suffix == ".java":
            _write_java_template(src, dest, project_dir, source_root, ctx)
            return
        if _write_sibling_resource(src, dest, project_dir, source_root, ctx):
            return
    _write_plain_template(src, dest, project_dir, ctx)


def _write_templates(staged: list[tuple[Path, Path]], out_dir: Path,
                     ctx: dict[str, str]) -> None:
    for src, dest in staged:
        _write_template_file(src, dest, out_dir, ctx)


def _write_emitter_runtime(rm: RenderModel, runtime_pkg: str, runtime_project: Path,
                           target_dir: Path) -> bool:
    """Write emitter-backed runtime sources; False when the legacy path applies."""
    from .runtime_templates import build_runtime_sources

    emitter_sources = build_runtime_sources(rm)
    if emitter_sources is None:
        return False
    for source in emitter_sources:
        text = _user_owned_text(source, rm, runtime_pkg) if source.user_owned else source.render()
        (target_dir / source.filename).write_text(
            text, encoding="utf-8", errors="surrogateescape", newline="\n")
    if any(source.user_owned for source in emitter_sources):
        _copy_logic_helpers(rm, runtime_pkg, runtime_project / "src")
    return True


def _write_variant_runtime(rm: RenderModel, ctx: dict[str, str], target_dir: Path) -> None:
    variant_dir = TEMPLATE_ROOT.parent / "variants" / rm.activity.kind
    if rm.activity.runtime_template:
        variant_dir = Path(rm.activity.runtime_template)
        if not variant_dir.is_absolute():
            variant_dir = TEMPLATE_ROOT.parent / "variants" / variant_dir
    for src in sorted(variant_dir.glob("*.java")):
        target = target_dir / _subst(src.name, ctx)
        target.write_text(_subst(src.read_text(errors="surrogateescape"), ctx, suffix=src.suffix),
                          errors="surrogateescape")


def _write_runtime_sources(rm: RenderModel, out_dir: Path, ctx: dict[str, str]) -> None:
    # Runtime activity classes: emitter-backed for built-in variants, with the
    # legacy template path kept for user-supplied runtimeTemplate directories.
    runtime_pkg = f"{rm.palette.package}.palette.{rm.palette.name.lower()}.runtime"
    runtime_project = out_dir / runtime_pkg
    target_dir = (runtime_project / "src").joinpath(*runtime_pkg.split("."))
    target_dir.mkdir(parents=True, exist_ok=True)
    if not _write_emitter_runtime(rm, runtime_pkg, runtime_project, target_dir):
        _write_variant_runtime(rm, ctx, target_dir)


def _write_activity_schema(rm: RenderModel, out_dir: Path) -> None:
    # The activity schema is generated from the descriptor, not templated.
    if rm.activity.input or rm.activity.output or rm.activity.fault:
        design = out_dir / f"{rm.palette.package}.palette.{rm.palette.name.lower()}.design"
        schema_dir = design / "schema"
        schema_dir.mkdir(parents=True, exist_ok=True)
        (schema_dir / f"{rm.activity.name}Schema.xsd").write_text(
            generate_activity_xsd(
                rm.activity.name,
                rm.palette.namespace,
                rm.activity.input,
                rm.activity.output,
                rm.activity.fault,
            )
        )


def _write_control_converters(rm: RenderModel, out_dir: Path) -> None:
    """Write the ControlConverters helper when a section binds a spinner or check box."""
    from .custom_tabs import design_package
    from .generator_sections import control_converters_code, control_converters_needed

    if not control_converters_needed(rm):
        return
    project = out_dir / f"{rm.palette.package}.palette.{rm.palette.name.lower()}.design"
    target = project / "src"
    for part in design_package(rm).split("."):
        target = target / part
    target.mkdir(parents=True, exist_ok=True)
    (target / "ControlConverters.java").write_text(
        control_converters_code(rm), encoding="utf-8", newline="\n")


def render(d: Descriptor | RenderModel, out_dir: str | Path,
           template_root: str | Path = TEMPLATE_ROOT) -> Path:
    rm = as_render_model(d)
    ctx = context_for(rm)
    ctx.update(_resource_runtime_ctx(rm))
    out = _prepare_out_dir(out_dir)
    staged = _collect_template_files(rm, Path(template_root), out, ctx)
    _write_templates(staged, out, ctx)
    _write_control_converters(rm, out)

    _generate_icons(out, ctx)
    _apply_descriptor_icons(rm, out)
    _write_runtime_sources(rm, out, ctx)
    _write_custom_tab_sections(rm, out)
    _write_button_handlers(rm, out)
    _write_activity_schema(rm, out)
    # Regenerate ecore/genmodel for all declared properties (supports multiple properties).
    _write_model_files(rm, out)
    return out
