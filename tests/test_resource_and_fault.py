"""Shared-resource injection and typed faults in the generated activity code."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import _normalise_user_text
from palettekit.render_model import build_render_model
from palettekit.runtime_templates import build_runtime_sources
from tests.bwenv import bw_home, require_classes

DESCRIPTOR = """palette:
  name: Conn
  displayName: Conn
  package: com.example.conn
  namespace: http://ns.example.com/bw/palette/conn
  version: 1.0.0
  provider: Example

sharedResources:
  - name: Link
    displayName: Link
    fields:
      - { name: host, type: string, label: Host, default: "localhost" }

activities:
  - name: Call
    kind: sync
    schema: inline
    resource: Link
    description: Calls out.
    properties:
      - { name: link, label: Link, moduleProperty: true }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
      - { name: details, type: string, optional: true }
  - name: Wait
    kind: async
    schema: inline
    resource: Link
    description: Waits.
    properties:
      - { name: link, label: Link, moduleProperty: true }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
  - name: Watch
    kind: starter
    schema: inline
    resource: Link
    description: Watches.
    properties:
      - { name: link, label: Link, moduleProperty: true }
    output:
      - { name: event, type: string }
  - name: Plain
    kind: sync
    schema: inline
    description: No resource and no fault.
    property: { name: factor, label: Factor, default: "2" }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""

RESOURCE = "com.example.conn.sharedresource.link.runtime.LinkResource"

# Classes the generated fault and activity sources import from BW and genxdm.
REQUIRED_CLASSES = (
    "com.tibco.bw.runtime.ActivityFault",
    "com.tibco.bw.runtime.ActivityLifecycleFault",
    "com.tibco.bw.runtime.ProcessContext",
    "com.tibco.bw.runtime.SyncActivity",
    "org.genxdm.Model",
    "org.genxdm.ProcessingContext",
    "org.genxdm.io.FragmentBuilder",
)


def _sources(tmp: Path, activity: str):
    path = tmp / "palette.yaml"
    path.write_text(DESCRIPTOR, encoding="utf-8")
    d = load(path)
    act = next(a for a in d.activities if a.name == activity)
    rm = build_render_model(d, activity=act)
    return rm, {s.filename: s for s in build_runtime_sources(rm)}



class SharedResourceInjectionTest(unittest.TestCase):
    def test_sync_stub_declares_the_injected_resource(self):
        with tempfile.TemporaryDirectory() as td:
            _, files = _sources(Path(td), "Call")
            stub = files["CallSynchronousActivity.java"].render()
        self.assertIn(f"import {RESOURCE};", stub)
        self.assertIn('@Property(name = "Link")', stub)
        self.assertIn("public LinkResource link;", stub)

    def test_async_and_starter_skeletons_declare_it_and_drop_the_sample_import(self):
        with tempfile.TemporaryDirectory() as td:
            for activity, filename in (("Wait", "WaitAsynchronousActivity.java"),
                                       ("Watch", "WatchEventSource.java")):
                _, files = _sources(Path(td), activity)
                text = files[filename].render()
                self.assertIn(f"import {RESOURCE};", text, activity)
                self.assertIn('@Property(name = "Link")', text, activity)
                self.assertIn("LinkResource link;", text, activity)
                self.assertNotIn("JavaGlobalInstanceResource", text, activity)

    def test_activity_without_a_resource_gets_nothing_extra(self):
        with tempfile.TemporaryDirectory() as td:
            _, files = _sources(Path(td), "Plain")
            stub = files["PlainSynchronousActivity.java"].render()
        self.assertNotIn("Resource", stub)
        self.assertNotIn("name = ", stub)

    def test_a_renamed_palette_keeps_the_resource_import_current(self):
        with tempfile.TemporaryDirectory() as td:
            rm, _ = _sources(Path(td), "Call")
            old = ("package x;\nimport old.pkg.sharedresource.link.runtime.LinkResource;\n"
                   "public class C { }\n")
            text = _normalise_user_text(old, rm, "com.example.conn.palette.conn.runtime")
        self.assertIn(f"import {RESOURCE};", text)
        self.assertNotIn("old.pkg", text)


class TypedFaultTest(unittest.TestCase):
    def test_fault_fields_generate_a_bean_and_an_exception(self):
        with tempfile.TemporaryDirectory() as td:
            _, files = _sources(Path(td), "Call")
            names = set(files)
            bean = files["CallFault.java"].render()
            exc = files["CallFaultException.java"].render()
            base = files["CallActivityBase.java"].render()
            stub = files["CallSynchronousActivity.java"].render()
        self.assertIn("CallFault.java", names)
        self.assertIn("public void setErrorCode(", bean)
        self.assertIn("public class CallFaultException extends Exception", exc)
        self.assertIn("catch (CallFaultException e)", base)
        self.assertIn("new QName(ns, \"CallFault\")", base)
        self.assertIn("throw a\n        // CallFaultException(code, message, fault).", stub)

    def test_no_fault_fields_means_no_fault_classes(self):
        with tempfile.TemporaryDirectory() as td:
            _, files = _sources(Path(td), "Plain")
            base = files["PlainActivityBase.java"].render()
        self.assertNotIn("PlainFault.java", files)
        self.assertNotIn("FaultException", base)

    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_generated_fault_code_compiles(self):
        classpath = require_classes(self, REQUIRED_CLASSES)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, files = _sources(tmp, "Call")
            src = tmp / "src"
            src.mkdir()
            for name, source in files.items():
                if not source.user_owned:
                    (src / name).write_text(source.render(), encoding="utf-8")
            (src / "CONNConstants.java").write_text(
                "package com.example.conn.palette.conn.runtime;\npublic interface CONNConstants { }\n")
            out = tmp / "out"
            out.mkdir()
            proc = subprocess.run(
                ["javac", "-d", str(out), "-cp", os.pathsep.join(classpath),
                 *map(str, sorted(src.glob("*.java")))], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
