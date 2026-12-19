"""Generated per-activity unit tests and the ``palettekit test --unit`` runner.

For every activity with a built-in runtime variant this module renders a
JUnit 5 test once under ``logic/test/<Activity>LogicTest.java`` next to the
descriptor (user-owned, like the ``logic/`` activity stubs: created once,
never overwritten).  The test lives in the activity's runtime package of the
*final* palette (every activity gets its own Java package), so it can call
the ``protected`` typed logic entry point and use the typed
``<Activity>Input`` / ``<Activity>Output`` beans directly.

No BW engine is started: the sync test calls ``execute(input)``, the async
test calls ``start(input, job)`` with a ``java.lang.reflect.Proxy``
``AsyncActivityController``, and the starter/signalin test exercises the
typed output bean (getters, plus ``writeFields`` against a real genxdm
``FragmentBuilder`` when the TxDM bridge is present, otherwise a recording
``FragmentBuilder`` proxy).  Everything the BW engine alone provides - XML
node decoding/encoding through a ``ProcessContext``, ``postExecute``,
``emit``/``newEvent``, shared-resource injection - is *not* exercised here;
use ``palettekit test`` / the headless engine for that.

``run_unit_tests`` builds the workspace (render + EMF codegen + compile,
reusing ``palettekit.build``), compiles ``logic/test/*.java`` against the
BW classpath plus the JUnit 5 jars shipped with BW, and runs them through
the JUnit Platform Launcher with a tiny generated runner - no Maven/Gradle.

The implementation lives in submodules; this package re-exports every name of
the former single module (public and private, including imported names), so
``palettekit.unit_test`` keeps its exact namespace.
"""

from __future__ import annotations

import hashlib as hashlib
import os as os
import re as re
import shutil as shutil
import subprocess as subprocess
import sys as sys
from dataclasses import dataclass as dataclass
from pathlib import Path as Path

from .. import build as buildmod  # noqa: F401 - re-exported under the old name
from .. import output as output
from ..descriptor import Activity as Activity
from ..descriptor import Descriptor as Descriptor
from ..descriptor import Field as Field
from ..descriptor import load as load
from ..errors import BuildError as BuildError
from ..errors import PaletteKitError as PaletteKitError
from ..generator import warn_orphan_logic as warn_orphan_logic
from ..java_emitter import java_string as java_string
from ..logic_codegen import _build_class as _build_class
from ..logic_codegen import _Class as _Class
from ..logic_codegen import getter_name as getter_name
from ..logic_codegen import setter_name as setter_name
from ..verify import verify_workspace as verify_workspace
from .context import _VARIANTS as _VARIANTS
from .context import _context as _context
from .context import _Ctx as _Ctx
from .context import _is_multi as _is_multi
from .context import _is_typed as _is_typed
from .context import _logic_dir as _logic_dir
from .context import _model_package as _model_package
from .context import _runtime_class as _runtime_class
from .context import _runtime_package as _runtime_package
from .context import _variant as _variant
from .context import logic_test_dir as logic_test_dir
from .context import test_file_name as test_file_name
from .fragments import _BANNER as _BANNER
from .fragments import _capturing_controller as _capturing_controller
from .fragments import _config_method as _config_method
from .fragments import _default_value_helper as _default_value_helper
from .fragments import _header as _header
from .fragments import _imports_for as _imports_for
from .fragments import _sample_input_method as _sample_input_method
from .generate import ensure_unit_tests as ensure_unit_tests
from .generate import find_unit_tests as find_unit_tests
from .generate import render_unit_test as render_unit_test
from .junit import _APIGUARDIAN_PATTERNS as _APIGUARDIAN_PATTERNS
from .junit import _JUNIT_SLOTS as _JUNIT_SLOTS
from .junit import _jar_for_slot as _jar_for_slot
from .junit import _junit_roots as _junit_roots
from .junit import _newest_jar as _newest_jar
from .junit import find_junit_jars as find_junit_jars
from .render import _recording_builder as _recording_builder
from .render import _render_async as _render_async
from .render import _render_starter as _render_starter
from .render import _render_sync as _render_sync
from .runner import _RUNNER_JAVA as _RUNNER_JAVA
from .runner import _build_workspace as _build_workspace
from .runner import _compile_and_run as _compile_and_run
from .runner import _compile_tests as _compile_tests
from .runner import _ensure_workspace_or_report as _ensure_workspace_or_report
from .runner import _find_tests_or_report as _find_tests_or_report
from .runner import _junit_jars_or_report as _junit_jars_or_report
from .runner import _prepare_unit_dir as _prepare_unit_dir
from .runner import _quote as _quote
from .runner import _resolve_bw_home as _resolve_bw_home
from .runner import _run_junit as _run_junit
from .runner import _run_with_argfile as _run_with_argfile
from .runner import _test_class_names as _test_class_names
from .runner import _test_classpath as _test_classpath
from .runner import _workspace_fingerprint as _workspace_fingerprint
from .runner import _workspace_ready as _workspace_ready
from .runner import run_unit_tests as run_unit_tests
from .samples import _DATE_SAMPLES as _DATE_SAMPLES
from .samples import _assert_expr as _assert_expr
from .samples import _bean as _bean
from .samples import _getter_assertions as _getter_assertions
from .samples import _needs_bigdecimal as _needs_bigdecimal
from .samples import _output_hints as _output_hints
from .samples import _populate_lines as _populate_lines
from .samples import _reserved as _reserved
from .samples import _sample_expr as _sample_expr

# The single-file module carried an __annotations__ dict (it annotated a module
# constant); keep the namespace shape identical.
__annotations__ = {}

# Namespace parity with the pre-split module: importing the submodules binds
# them as attributes of this package, which the single-file module did not
# expose. The submodules stay in sys.modules, so
# ``import palettekit.unit_test.<submodule>`` keeps working. ``__path__`` is
# kept: this facade is a package and must not pretend otherwise.
for _name in (
    "context",
    "fragments",
    "generate",
    "junit",
    "render",
    "runner",
    "samples",
):
    globals().pop(_name, None)
del _name
