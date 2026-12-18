"""Drive BusinessWorks' own headless design-time console (``bwdesign``).

BW 6 ships ``bwdesign`` - an Eclipse launcher for the design-time product
whose stdin is a small command console (``bwdesign [options] command <args>``).
The console exposes the same project/process/activity operations as Studio::

    system:createBWApplicationModule DemoApp MainProcess 1.0.0
    system:createActivity DemoApp demoapp.MainProcess bw.generalactivities.timer
    system:validate DemoApp
    system:export -e DemoApp.application /tmp/out

PaletteKit uses that console instead of hand-writing ``.bwp`` XML:
this module turns a descriptor (plus the activity metadata the SDK already
knows) into a console script, runs it in a throw-away Eclipse workspace and
collects the generated BW projects.  The headless profile has no
``configureActivity``/``createTest*`` commands, so property values and simple
input mappings are written into the generated ``.bwp`` between the creation
run and the validation run (see :func:`configure_process_text`).

Everything here is optional: :func:`find_bwdesign` returns ``None`` when BW is
not installed, and callers fall back to the pre-built demo application.
"""

from __future__ import annotations

from . import runner as _runner
from .demo import (
    _input_node,
    _input_nodes,
    demo_app_from_descriptor,
)
from .model import (
    _CONTROL_SAMPLE_VALUES,
    _SAMPLE_VALUES,
    TIMER_ACTIVITY_TYPE_ID,
    BwDesignResult,
    DemoActivity,
    DemoApp,
    DemoBuild,
    DemoInput,
    DemoResource,
    DemoResourceBinding,
    DemoResourceField,
    _split_qname,
    activity_type_id,
    micro_version,
    sample_value,
)
from .process import (
    _CONTROL_CHARS,
    _INPUT_NODE,
    _XSD_CONSTRUCTORS,
    _XSD_NAMESPACE,
    _add_conversation,
    _add_conversation_property,
    _add_conversation_set,
    _cap_first,
    _check_console_safe,
    _conversation_correlation,
    _conversation_definitions,
    _ensure_fault_element,
    _input_child_xml,
    _input_node_name,
    _input_xml,
    _ordered_activities,
    _process_target_namespace,
    _set_input_binding,
    _set_single_appnode,
    _set_value_attribute,
    _signal_output_namespace,
    _xpath_string_literal,
    _xslt_with_inputs,
    configure_demo_process,
    configure_process_text,
    console_commands,
    console_script,
    console_value,
)
from .resources import (
    _add_resource_variables,
    _picked_resource_name,
    _resource_bindings,
    _resource_entries,
    _resource_extension,
    _resource_field,
    _resource_fields,
    _resource_for_property,
    _resource_variable,
    _write_demo_resources,
    _xml_id,
    _xml_prefix,
    resource_text,
)
from .runner import (
    _ANSI,
    _ERROR_MARKERS,
    _POSIX_SUFFIXES,
    _WINDOWS_SUFFIXES,
    WORKSPACE_OPTION,
    _clear_stale_projects,
    _combine_results,
    _copy_outputs,
    _copy_project,
    _followup_commands,
    _run_followups,
    error_lines,
    find_bwdesign,
    launcher_suffixes,
    materialize_demo_app,
    palette_link_for,
    run_console,
    strip_ansi,
    tail,
)
from .schema import (
    _local_name,
    _merge_inputs,
    _resolve_qname,
    _schema_index,
    _schema_input_nodes,
    _xsd_element_node,
    _xsd_particle,
    _xsd_particle_branch,
    _xsd_simple_sample,
    _xsd_type_sample,
)
from .xmlutil import _escape_xml_attr, _xml_text

__all__ = [
    "TIMER_ACTIVITY_TYPE_ID",
    "WORKSPACE_OPTION",
    "BwDesignResult",
    "DemoActivity",
    "DemoApp",
    "DemoBuild",
    "DemoInput",
    "DemoResource",
    "DemoResourceBinding",
    "DemoResourceField",
    "activity_type_id",
    "configure_demo_process",
    "configure_process_text",
    "console_commands",
    "console_script",
    "console_value",
    "demo_app_from_descriptor",
    "error_lines",
    "find_bwdesign",
    "launcher_suffixes",
    "materialize_demo_app",
    "micro_version",
    "palette_link_for",
    "resource_text",
    "run_console",
    "sample_value",
    "strip_ansi",
    "tail",
    "_ANSI",
    "_CONTROL_CHARS",
    "_CONTROL_SAMPLE_VALUES",
    "_ERROR_MARKERS",
    "_INPUT_NODE",
    "_POSIX_SUFFIXES",
    "_SAMPLE_VALUES",
    "_WINDOWS_SUFFIXES",
    "_XSD_CONSTRUCTORS",
    "_XSD_NAMESPACE",
    "_add_conversation",
    "_add_conversation_property",
    "_add_conversation_set",
    "_add_resource_variables",
    "_cap_first",
    "_check_console_safe",
    "_clear_stale_projects",
    "_combine_results",
    "_conversation_correlation",
    "_conversation_definitions",
    "_copy_outputs",
    "_copy_project",
    "_ensure_fault_element",
    "_escape_xml_attr",
    "_followup_commands",
    "_input_child_xml",
    "_input_node",
    "_input_node_name",
    "_input_nodes",
    "_input_xml",
    "_local_name",
    "_merge_inputs",
    "_ordered_activities",
    "_picked_resource_name",
    "_process_target_namespace",
    "_resolve_qname",
    "_resource_bindings",
    "_resource_entries",
    "_resource_extension",
    "_resource_field",
    "_resource_fields",
    "_resource_for_property",
    "_resource_variable",
    "_run_followups",
    "_schema_index",
    "_schema_input_nodes",
    "_set_input_binding",
    "_set_single_appnode",
    "_set_value_attribute",
    "_signal_output_namespace",
    "_split_qname",
    "_write_demo_resources",
    "_xml_id",
    "_xml_prefix",
    "_xml_text",
    "_xpath_string_literal",
    "_xsd_element_node",
    "_xsd_particle",
    "_xsd_particle_branch",
    "_xsd_simple_sample",
    "_xsd_type_sample",
    "_xslt_with_inputs",
]

# Exposed for tests patching ``palettekit.bwdesign.subprocess.Popen``.
subprocess = _runner.subprocess
