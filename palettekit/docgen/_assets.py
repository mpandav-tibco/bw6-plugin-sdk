"""Static assets shipped with the generated guide."""

STYLE_CSS = """\
:root { color-scheme: light dark; }
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; line-height: 1.5;
  margin: 0 auto; max-width: 62rem; padding: 1rem 1.25rem 3rem;
  background: #ffffff; color: #1a1a1a; }
a { color: #0645ad; }
a:focus-visible, a:hover { outline: 2px solid #0645ad; outline-offset: 2px; }
nav ul { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; list-style: none; padding: 0; }
nav a { text-decoration: none; }
table { border-collapse: collapse; margin: 1rem 0; width: 100%; }
caption { text-align: left; font-weight: 600; padding-bottom: 0.25rem; }
th, td { border: 1px solid #8a8a8a; padding: 0.35rem 0.5rem; text-align: left;
  vertical-align: top; }
thead th { background: #eeeeee; }
code, pre { font-family: ui-monospace, "Cascadia Mono", Consolas, monospace; }
pre { border: 1px solid #8a8a8a; padding: 0.75rem; overflow-x: auto; }
h1 { border-bottom: 2px solid #8a8a8a; padding-bottom: 0.25rem; }
footer { border-top: 1px solid #8a8a8a; margin-top: 3rem; font-size: 0.9em; }
@media (prefers-color-scheme: dark) {
  body { background: #161616; color: #e8e8e8; }
  a { color: #8ab4f8; }
  a:focus-visible, a:hover { outline-color: #8ab4f8; }
  thead th { background: #2a2a2a; }
  th, td, pre { border-color: #6a6a6a; }
  h1, footer { border-color: #6a6a6a; }
}
"""
