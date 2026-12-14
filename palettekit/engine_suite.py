"""Build BWUT ``TestSuiteDTO`` XML from BW ``.bwt`` emulation files.

The BW engine's ``/bwut/tests/runtest`` endpoint does not take a ``.bwt`` file
directly: the Maven plugin (``AssertionsLoader``/``TestFileParser``) converts
each ``.bwt`` into a ``TestSuiteDTO`` document first. This module implements the
subset needed by PaletteKit's demo suites - process-level tests without
assertions or mocks - so ``palettekit test`` can drive the engine without Maven.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape


@dataclass
class ProcessTest:
    """One ``ProcessNode`` from a ``.bwt`` file."""

    process_id: str
    process_name: str
    module_name: str
    component_name: str = ""
    test_case_file: str = ""
    assertions: list[dict] = field(default_factory=list)


@dataclass
class TestSuite:
    module_name: str
    module_version: str
    app_name: str
    app_version: str
    processes: list[ProcessTest] = field(default_factory=list)
    show_failure_details: bool = True


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_bwt(path: Path, module_name: str = "") -> list[ProcessTest]:
    """Parse a ``.bwt`` emulation file into process tests.

    Only ``ProcessNode`` entries are understood; activity assertions are
    carried over as plain attribute dictionaries for future use.
    """
    path = Path(path)
    root = ET.parse(path).getroot()
    location = root.get("location", "")
    tests: list[ProcessTest] = []
    for node in root.iter():
        if _local(node.tag) != "ProcessNode":
            continue
        process_id = node.get("Id", "")
        if not process_id:
            continue
        assertions = []
        for child in node:
            if _local(child.tag) == "Assertion":
                assertions.append(dict(child.attrib))
        tests.append(ProcessTest(
            process_id=process_id,
            process_name=node.get("Name", process_id),
            module_name=node.get("moduleName", module_name),
            component_name=node.get("componentProcessName", ""),
            test_case_file=location,
            assertions=assertions,
        ))
    return tests


def _package_name(process_id: str) -> str:
    return process_id.rsplit(".", 1)[0] if "." in process_id else process_id


def suite_from_bwt_files(bwt_files: list[Path], *, module_name: str, module_version: str,
                         app_name: str, app_version: str,
                         show_failure_details: bool = True) -> TestSuite:
    suite = TestSuite(module_name=module_name, module_version=module_version,
                      app_name=app_name, app_version=app_version,
                      show_failure_details=show_failure_details)
    for bwt in bwt_files:
        suite.processes.extend(parse_bwt(Path(bwt), module_name))
    return suite


def suite_to_xml(suite: TestSuite) -> str:
    """Serialize a :class:`TestSuite` to the ``TestSuiteDTO`` XML the engine expects.

    The JAXB root name is the default derived from the DTO class
    (``TestSuiteDTO`` -> ``testSuiteDTO``).
    """
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<testSuiteDTO xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
    ]
    lines.append("    <moduleInfo>")
    lines.append(f"        <appName>{escape(suite.app_name)}</appName>")
    lines.append(f"        <appVersion>{escape(suite.app_version)}</appVersion>")
    lines.append(f"        <moduleName>{escape(suite.module_name)}</moduleName>")
    lines.append(f"        <moduleVersion>{escape(suite.module_version)}</moduleVersion>")
    lines.append("    </moduleInfo>")
    lines.append(f"    <showFailureDetails>{'true' if suite.show_failure_details else 'false'}</showFailureDetails>")
    # group process tests by process id like AssertionsLoader.getProcessTestSet().
    # The DTO lists are raw Lists, so JAXB needs the xsi:type hints to know the
    # concrete item classes on unmarshalling (this is exactly what the Maven
    # plugin's marshaller emits).
    grouped: dict[str, list[ProcessTest]] = {}
    for test in suite.processes:
        grouped.setdefault(test.process_id, []).append(test)
    for process_id, tests in grouped.items():
        first = tests[0]
        lines.append('    <testSetList xsi:type="testSetDTO">')
        if first.component_name:
            lines.append(f"        <componentName>{escape(first.component_name)}</componentName>")
        lines.append(f"        <packageName>{escape(_package_name(process_id))}</packageName>")
        lines.append(f"        <processName>{escape(first.process_name)}</processName>")
        for test in tests:
            lines.append('        <testCaseList xsi:type="testCaseDTO">')
            if test.test_case_file:
                lines.append(f"            <testCaseFile>{escape(test.test_case_file)}</testCaseFile>")
            lines.append("        </testCaseList>")
        lines.append("    </testSetList>")
    lines.append("</testSuiteDTO>")
    return "\n".join(lines) + "\n"


def write_suite_xml(bwt_files: list[Path], out: Path, *, module_name: str,
                    module_version: str, app_name: str, app_version: str) -> Path:
    suite = suite_from_bwt_files(bwt_files, module_name=module_name,
                                 module_version=module_version, app_name=app_name,
                                 app_version=app_version)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(suite_to_xml(suite), encoding="utf-8")
    return out
