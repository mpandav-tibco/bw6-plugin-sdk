# PaletteKit CLI reference

Command-line reference for `palettekit`; run `palettekit <command> --help` for the same text.

## `palettekit`

Descriptor-driven BusinessWorks 6 extension SDK

```
palettekit [-h]
                  {generate,plan,validate,ui,mcp,build,install,package,engine,test,dev,uninstall,repair,init,doctor,clean,reference,schema,docs} ...
```

Commands: `generate`, `plan`, `validate`, `ui`, `mcp`, `build`, `install`, `package`, `engine`, `test`, `dev`, `uninstall`, `repair`, `init`, `doctor`, `clean`, `reference`, `schema`, `docs`

### `palettekit generate`

```
palettekit generate [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |

### `palettekit plan`

```
palettekit plan [-h] [-d DESCRIPTOR] [-o OUT] [--json]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--json` | emit machine-readable JSON |

### `palettekit validate`

```
palettekit validate [-h] [-d DESCRIPTOR] [--json]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `--json` | emit machine-readable JSON |

### `palettekit ui`

```
palettekit ui [-h] [-d DESCRIPTOR] [--host HOST] [--port PORT]
                     [--no-browser]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `--host HOST` | bind address (default: 127.0.0.1) |
| `--port PORT` | HTTP port (default: 8765) |
| `--no-browser` | do not open a browser window |

### `palettekit mcp`

```
palettekit mcp [-h] [-d DESCRIPTOR] [--root ROOT]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `--root ROOT` | sandbox root for path tools (default: the descriptor's parent) |

### `palettekit build`

```
palettekit build [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                        [--no-install] [--no-docs] [--no-emf-codegen]
                        [--jobs JOBS]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--no-install` | stop after assembling build/dist/; do not install into BW6/Studio |
| `--no-docs` | skip writing the HTML user guide into the palette |
| `--no-emf-codegen` | reuse the template model classes instead of regenerating them |
| `--jobs JOBS` | number of parallel model generation jobs |

### `palettekit install`

```
palettekit install [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                          [--no-studio] [--package PACKAGE]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--no-studio` | skip p2 installation into Studio |
| `--package PACKAGE` | install from a package zip created by 'palettekit package' |

### `palettekit package`

```
palettekit package [-h] [-d DESCRIPTOR] [-o OUT] [--no-docs]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--no-docs` | exclude doc/ from the package |

### `palettekit engine`

```
palettekit engine [-h] [--bw-home BW_HOME] [-w WORKSPACE] [--app APP]
                         [--studio-launch] [--port PORT] [--timeout TIMEOUT]
                         [--osgi-command OSGI_COMMAND] [--suite-xml SUITE_XML]
                         [--report-out REPORT_OUT] [--keep]
                         [--config-dir CONFIG_DIR] [--test-mode]
                         [--custom-args-file CUSTOM_ARGS_FILE] [--keep-config]
```

| Argument | Description |
|---|---|
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `-w, --workspace WORKSPACE` | Studio workspace containing .com.tibco.bw.rad/runtime.target |
| `--app APP` | BW project directory (repeatable) |
| `--studio-launch` | reuse the launch configuration Studio generated for this workspace |
| `--port PORT` | HTTP port (default: 8090) |
| `--timeout TIMEOUT` | seconds to wait for the application to be ready (default: 300) |
| `--osgi-command OSGI_COMMAND` | OSGi command to run after startup (repeatable) |
| `--suite-xml SUITE_XML` | BW test suite XML posted to /bwut/tests/runtest |
| `--report-out REPORT_OUT` | write the test report to this file |
| `--keep` | leave the engine running |
| `--config-dir CONFIG_DIR` | write the generated OSGi config/logs here (default: a temp dir) |
| `--test-mode` | run in BW test mode, needed for /bwut; process starters do not fire in this mode (implied by --suite-xml) |
| `--custom-args-file CUSTOM_ARGS_FILE` | extra JVM/engine arguments file (one per line) |
| `--keep-config` | keep the generated OSGi config dir/logs |

### `palettekit test`

```
palettekit test [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                       [--unit] [--workspace WORKSPACE] [--port PORT]
                       [--timeout TIMEOUT] [--suite-xml SUITE_XML]
                       [--report-out REPORT_OUT] [--dry-run] [--generate-demo]
                       [--demo-dir DEMO_DIR] [--force] [--demo-export]
                       [--bwdesign-timeout BWDESIGN_TIMEOUT]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--unit` | run the generated per-activity JUnit 5 logic tests (logic/test) without starting the BW engine |
| `--workspace, -w WORKSPACE` | Studio workspace with a BWApplication launch configuration |
| `--port PORT` | HTTP port (default: 8090) |
| `--timeout TIMEOUT` | seconds to wait for the application to be ready |
| `--suite-xml SUITE_XML` | use this suite XML instead of generating one |
| `--report-out REPORT_OUT` | write the engine test report here |
| `--dry-run` | prepare the suite and print the command without starting the engine |
| `--generate-demo` | create the demo BW application with BW's headless designer (bwdesign) |
| `--demo-dir DEMO_DIR` | demo BW application directory: read from here, or with --generate-demo write the generated projects here (default: demo.appDir when testing, <out>/demo-bwapp when generating) |
| `--force` | with --generate-demo, replace an existing demo application directory |
| `--demo-export` | validate and export the generated application as an EAR |
| `--bwdesign-timeout BWDESIGN_TIMEOUT` | seconds to wait for bwdesign (default 900) |

### `palettekit dev`

```
palettekit dev [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                      [--interval INTERVAL] [--once] [--no-emf-codegen]
                      [--jobs JOBS]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--interval INTERVAL` | seconds between rebuild checks (default: 2.0) |
| `--once` | run one build/install cycle and exit |
| `--no-emf-codegen` | reuse the template model classes instead of regenerating them |
| `--jobs JOBS` | number of parallel model generation jobs |

### `palettekit uninstall`

```
palettekit uninstall [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                            [--no-studio] [--purge]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--no-studio` | skip p2 removal from Studio |
| `--purge` | also delete the palette files |

### `palettekit repair`

```
palettekit repair [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                         [--no-studio] [--json]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--no-studio` | skip Studio p2 repair |
| `--json` | emit machine-readable JSON |

### `palettekit init`

```
palettekit init [-h] [--name NAME] [--package PACKAGE] directory
```

| Argument | Description |
|---|---|
| `directory` | target directory for the new palette |
| `--name NAME` | palette name (default: MyTools) |
| `--package PACKAGE` | Java package and bundle prefix (default: com.example.bw.mytools) |

### `palettekit doctor`

```
palettekit doctor [-h] [--bw-home BW_HOME] [--json]
```

| Argument | Description |
|---|---|
| `--bw-home BW_HOME` | TIBCO/BW installation home (default: auto-detected) |
| `--json` | emit machine-readable JSON |

### `palettekit clean`

```
palettekit clean [-h] [-o OUT]
```

| Argument | Description |
|---|---|
| `-o, --out OUT` | output directory to remove (default: build) |

### `palettekit reference`

```
palettekit reference [-h]
```

### `palettekit schema`

```
palettekit schema [-h] [-o OUT]
```

| Argument | Description |
|---|---|
| `-o, --out OUT` | write the schema to this file instead of stdout |

### `palettekit docs`

```
palettekit docs [-h] [-d DESCRIPTOR] [-o OUT]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory for the guide |

