"""The generated Advanced property tab exists only when it has properties.

Registering ``<Activity>AdvancedSection`` unconditionally shows an empty
Advanced tab in BW Studio for activities that declare no ``tab: advanced``
property. The section class and its ``plugin.xml`` registration are therefore
generated only when ``activity.advanced_properties`` is non-empty; the
General tab is always generated.
"""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render

_BASE = """palette:
  name: AdvTools
  displayName: Adv Tools
  package: com.example.advtools
  namespace: http://ns.example.com/bw/palette/advtools
  version: 1.0.0
  provider: Example

activities:
  - name: Probe
    description: Probes a target.
    kind: sync
{extra}    properties:
      - {{ name: route, label: Route, default: main }}
{advanced}    input:
      - {{ name: ping, type: string }}
    output:
      - {{ name: pong, type: string }}
"""

_ADVANCED = '      - { name: retryCount, label: Retry Count, type: int, default: "3", tab: advanced }\n'

_CUSTOM = """    customTabs:
      - { name: Diagnostics, label: Diagnostics }
"""


def _write(tmp: Path, *, advanced: bool = False, custom: bool = False,
           dynamic: bool = False) -> Path:
    text = _BASE.format(
        extra=(_CUSTOM if custom else "") + ("    schema: dynamic\n" if dynamic else ""),
        advanced=_ADVANCED if advanced else "")
    path = tmp / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _render(tmp: Path, **kwargs):
    workspace = tmp / "ws"
    render(load(_write(tmp, **kwargs)), workspace)
    return workspace


def _design_plugin_xml(workspace: Path) -> tuple[Path, str]:
    hits = sorted(h for h in workspace.rglob("plugin.xml")
                  if any(part.endswith(".design") for part in h.relative_to(workspace).parts))
    assert hits, f"no design plugin.xml under {workspace}"
    return hits[0], hits[0].read_text(encoding="utf-8")


def _section_ids(plugin_xml: str) -> list[str]:
    root = ET.fromstring(plugin_xml)
    return [e.get("id") for e in root.iter("propertySection")]


class AdvancedTabGenerationTest(unittest.TestCase):
    def test_without_advanced_properties_no_section_class_or_registration(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = _render(Path(td))
            self.assertEqual(list(workspace.rglob("ProbeAdvancedSection.java")), [])
            _, plugin_xml = _design_plugin_xml(workspace)
            self.assertEqual(_section_ids(plugin_xml), ["bw.advtools.probe.general"])
            self.assertNotIn("ProbeAdvancedSection", plugin_xml)
            self.assertNotIn("tibco.bw.activity.property.tab.advanced", plugin_xml)
            self.assertTrue(list(workspace.rglob("ProbeGeneralSection.java")))

    def test_with_advanced_properties_section_class_and_registration_kept(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = _render(Path(td), advanced=True)
            hits = list(workspace.rglob("ProbeAdvancedSection.java"))
            self.assertEqual(len(hits), 1)
            self.assertIn("retryCount", hits[0].read_text(encoding="utf-8"))
            _, plugin_xml = _design_plugin_xml(workspace)
            self.assertEqual(_section_ids(plugin_xml), [
                "bw.advtools.probe.general",
                "bw.advtools.probe.advanced",
            ])
            advanced = next(e for e in ET.fromstring(plugin_xml).iter("propertySection")
                            if e.get("id") == "bw.advtools.probe.advanced")
            cls = "com.example.advtools.palette.advtools.design.probe.ProbeAdvancedSection"
            self.assertEqual(advanced.get("class"), cls)
            self.assertEqual(advanced.get("filter"), cls)
            self.assertEqual(advanced.get("tab"), "tibco.bw.activity.property.tab.advanced")

    def test_model_helper_is_still_generated_without_advanced_properties(self):
        # The AdvancedConfig EMF attribute / ModelHelper line are compatibility
        # plumbing (null defaults when no advanced property exists), not the
        # Advanced tab itself, so they stay.
        with tempfile.TemporaryDirectory() as td:
            workspace = _render(Path(td))
            hits = list(workspace.rglob("ProbeModelHelper.java"))
            self.assertEqual(len(hits), 1)
            self.assertIn("setAdvancedConfig(null)", hits[0].read_text(encoding="utf-8"))

    def test_custom_and_editor_sections_follow_general_without_advanced(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = _render(Path(td), custom=True, dynamic=True)
            _, plugin_xml = _design_plugin_xml(workspace)
            self.assertEqual(_section_ids(plugin_xml), [
                "bw.advtools.probe.general",
                "bw.advtools.probe.diagnostics",
                "bw.advtools.probe.inputEditor",
                "bw.advtools.probe.outputEditor",
            ])

    def test_custom_and_editor_sections_follow_advanced_when_present(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = _render(Path(td), advanced=True, custom=True, dynamic=True)
            _, plugin_xml = _design_plugin_xml(workspace)
            self.assertEqual(_section_ids(plugin_xml), [
                "bw.advtools.probe.general",
                "bw.advtools.probe.advanced",
                "bw.advtools.probe.diagnostics",
                "bw.advtools.probe.inputEditor",
                "bw.advtools.probe.outputEditor",
            ])


if __name__ == "__main__":
    unittest.main()
