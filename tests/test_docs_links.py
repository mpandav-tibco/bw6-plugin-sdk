"""Check that the docs site never links to a page excluded from it.

MkDocs 1.6 reports a link to a page listed in ``exclude_docs`` at INFO level,
so ``mkdocs build --strict`` cannot fail on it. This test resolves the links
itself for every published page (the ``nav``) and every example README that
``docs/examples/*.md`` pulls in with ``pymdownx.snippets``.
"""

from __future__ import annotations

import fnmatch
import posixpath
import re
import unittest
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

import yaml

ROOT = Path(__file__).resolve().parents[1]
MKDOCS_YML = ROOT / "mkdocs.yml"
DOCS_DIR = ROOT / "docs"

_INCLUDE = re.compile(r"--8<--\s+[\"']([^\"']+)[\"']")
_INLINE_LINK = re.compile(r"\[[^\]]*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+[\"'(][^)]*)?\)")
_REFERENCE_LINK = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(\S+)")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


class _TolerantLoader(yaml.SafeLoader):
    """SafeLoader that accepts unknown tags (e.g. ``!!python/name:``) as None."""


def _unknown_tag(loader, tag_suffix, node):
    return None


_TolerantLoader.add_multi_constructor("!", _unknown_tag)
_TolerantLoader.add_multi_constructor("tag:yaml.org,2002:python/name:", _unknown_tag)


def _load_config():
    with MKDOCS_YML.open(encoding="utf-8") as handle:
        return yaml.load(handle, Loader=_TolerantLoader)


def _nav_pages(nav):
    if isinstance(nav, str):
        yield nav
    elif isinstance(nav, dict):
        for value in nav.values():
            yield from _nav_pages(value)
    elif isinstance(nav, list):
        for item in nav:
            yield from _nav_pages(item)


def _exclude_patterns(config):
    text = config.get("exclude_docs") or ""
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def _is_excluded(rel_path, patterns):
    """Mirror MkDocs' gitwildmatch matching for the patterns this repo uses."""
    parts = PurePosixPath(rel_path).parts
    for pattern in patterns:
        candidate = pattern.lstrip("/")
        if "/" not in candidate:
            # A pattern without a slash matches a file or directory name at any depth.
            if any(fnmatch.fnmatchcase(part, candidate) for part in parts):
                return True
        elif fnmatch.fnmatchcase(rel_path, candidate):
            return True
    return False


def _links(text):
    """Yield ``(line_number, target)`` for markdown links outside fenced code."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = _FENCE.match(line)
        if match:
            marker = match.group(1)[0]
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence is not None:
            continue
        for match in _INLINE_LINK.finditer(line):
            yield number, match.group(1).strip("<>")
        reference = _REFERENCE_LINK.match(line)
        if reference:
            yield number, reference.group(1).strip("<>")


def _docs_target(target, source, repo_url):
    """Return the docs-relative path a link points at, or ``None``.

    ``source`` is the repo-relative path of the file holding the link. Only
    links that can name a docs page (relative ``*.md`` links and absolute
    GitHub links into this repository's ``docs/``) are resolved.
    """
    target = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not target:
        return None
    prefix = repo_url.rstrip("/") + "/blob/"
    if target.startswith(prefix):
        parts = target[len(prefix) :].split("/")
        if len(parts) >= 3 and parts[1] == "docs":
            return "/".join(parts[2:])
        return None
    if "://" in target or target.startswith(("mailto:", "tel:", "/")):
        return None
    if not target.endswith(".md"):
        return None
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
    if resolved.startswith(".."):
        return None
    if resolved.startswith("docs/"):
        return resolved[len("docs/") :]
    return None


def _check_links(source, text, patterns, repo_url):
    failures = []
    for number, target in _links(text):
        rel_path = _docs_target(target, source, repo_url)
        if rel_path is not None and _is_excluded(rel_path, patterns):
            failures.append(f"{source}:{number}: link to excluded page {target!r} ({rel_path})")
    return failures


def _included_readmes():
    """Yield ``(source, text, include)`` for every README included by a docs/examples page.

    ``text`` is ``None`` when the included file does not exist.
    """
    for page in sorted((DOCS_DIR / "examples").glob("*.md")):
        text = page.read_text(encoding="utf-8")
        for match in _INCLUDE.finditer(text):
            include = match.group(1).split(":")[0].replace("\\", "/")
            readme = ROOT / include
            if not readme.is_file():
                line = text[: match.start()].count("\n") + 1
                yield f"docs/examples/{page.name}:{line}", None, include
                continue
            yield include, readme.read_text(encoding="utf-8"), include


def _collect_failures():
    config = _load_config()
    patterns = _exclude_patterns(config)
    repo_url = config.get("repo_url") or ""
    checked = []
    failures = []
    for page in _nav_pages(config.get("nav")):
        if not page.endswith(".md"):
            continue
        path = DOCS_DIR / page
        if path.is_file():
            checked.append(f"docs/{page}")
            failures.extend(
                _check_links(f"docs/{page}", path.read_text(encoding="utf-8"), patterns, repo_url)
            )
    for source, text, include in _included_readmes():
        checked.append(source)
        if text is None:
            failures.append(f"{source}: included file {include} does not exist")
        else:
            failures.extend(_check_links(source, text, patterns, repo_url))
    return patterns, checked, failures


class DocsLinksTest(unittest.TestCase):
    def test_every_published_page_avoids_excluded_pages(self):
        patterns, checked, failures = _collect_failures()
        self.assertTrue(patterns, "mkdocs.yml declares no exclude_docs patterns")
        self.assertTrue(checked, "no published pages or included example READMEs were found")
        self.assertTrue(
            any(source.startswith("examples/") for source in checked),
            "no included example README was found",
        )
        self.assertEqual([], failures, "\n".join(failures))

    def test_detector_flags_excluded_targets_and_skips_code_blocks(self):
        text = "[visible](SDK.md#design)\n```\n[fenced](SDK.md)\n```\n"
        failures = _check_links("docs/page.md", text, ["SDK.md"], "https://example.com/repo")
        self.assertEqual(1, len(failures))
        self.assertIn("docs/page.md:1", failures[0])
        self.assertIn("SDK.md#design", failures[0])


if __name__ == "__main__":
    unittest.main()
