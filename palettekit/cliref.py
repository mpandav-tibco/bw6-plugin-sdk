"""Render the argparse tree as Markdown."""

from __future__ import annotations

import argparse


def _subparsers(parser: argparse.ArgumentParser):
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action
    return None


def _table(rows: list[tuple[str, str]], lines: list[str]) -> None:
    if not rows:
        return
    lines += ["| Argument | Description |", "|---|---|"]
    for name, help_text in rows:
        text = (help_text or "").replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{name}` | {text} |")
    lines.append("")


def _render(parser: argparse.ArgumentParser, lines: list[str], level: int) -> None:
    lines.append(f"{'#' * level} `{parser.prog}`")
    lines.append("")
    if parser.description:
        lines.append(parser.description)
        lines.append("")
    lines.append("```")
    lines.append(parser.format_usage().strip().removeprefix("usage: "))
    lines.append("```")
    lines.append("")

    options = []
    positionals = []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if isinstance(action, argparse._SubParsersAction):
            continue
        if action.option_strings:
            names = ", ".join(action.option_strings)
            if action.nargs != 0:
                names += f" {action.metavar or action.dest.upper()}"
            options.append((names, action.help or ""))
        else:
            positionals.append((str(action.metavar or action.dest), action.help or ""))

    _table(positionals, lines)
    _table(options, lines)

    sub = _subparsers(parser)
    if sub:
        lines.append("Commands: " + ", ".join(f"`{name}`" for name in sub.choices))
        lines.append("")
        for _name, child in sub.choices.items():
            _render(child, lines, level + 1)


def render(parser: argparse.ArgumentParser) -> str:
    lines = ["# PaletteKit CLI reference", "",
             "Command-line reference for `palettekit`; run `palettekit <command> "
             "--help` for the same text.", ""]
    _render(parser, lines, 2)
    return "\n".join(lines).rstrip() + "\n"
