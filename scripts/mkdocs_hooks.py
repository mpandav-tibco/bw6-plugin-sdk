"""MkDocs hook for the Examples pages.

The example READMEs are written to live in ``examples/<name>/``, so a few of
their relative links point outside the page that includes them. They are
included on ``docs/examples/<name>.md`` verbatim with ``pymdownx.snippets``.
MkDocs validates links after the Markdown tree is built, so this hook adds a
small treeprocessor that rewrites those links to the matching page before
validation runs.

Keep the mapping in sync when an example README gains a cross-example link.
"""

from __future__ import annotations

from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor

# key: href as written in the example README (relative to its own directory)
# value: href on the standalone example page (docs/examples/<name>.md)
_EXAMPLE_LINKS = {
    "../multifile-descriptor/README.md": "multifile-descriptor.md",
    "../../docs/ACTIVITY-LOGIC.md": "../ACTIVITY-LOGIC.md",
}


class _FixExampleLinksTreeprocessor(Treeprocessor):
    def run(self, root):
        for element in root.iter():
            href = element.get("href")
            if href in _EXAMPLE_LINKS:
                element.set("href", _EXAMPLE_LINKS[href])
        return root


class _FixExampleLinksExtension(Extension):
    def extendMarkdown(self, md):
        # MkDocs' relative-link validator runs at priority 0; run before it.
        md.treeprocessors.register(
            _FixExampleLinksTreeprocessor(md), "fix_example_links", 10
        )


def on_config(config):
    config["markdown_extensions"].append(_FixExampleLinksExtension())
    return config
