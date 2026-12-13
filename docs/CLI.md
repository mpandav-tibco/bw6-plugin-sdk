# PaletteKit CLI reference

Generated from the argparse definition. Do not edit by hand.

## `palettekit`

Descriptor-driven BusinessWorks 6 extension prototype

```
palettekit [-h]
                  {generate,plan,build,install,engine,dev,uninstall,init,doctor,clean,reference} ...
```

Commands: `generate`, `plan`, `build`, `install`, `engine`, `dev`, `uninstall`, `init`, `doctor`, `clean`, `reference`

### `palettekit generate`

```
palettekit generate [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` |  |

### `palettekit plan`

```
palettekit plan [-h] [-d DESCRIPTOR] [-o OUT]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |

### `palettekit build`

```
palettekit build [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                        [--no-install] [--no-emf-codegen] [--jobs JOBS]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` |  |
| `--no-install` |  |
| `--no-emf-codegen` | reuse the template model Java instead of running EMF codegen |
| `--jobs JOBS` | parallel EMF codegen jobs |

### `palettekit install`

```
palettekit install [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                          [--no-studio]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` |  |
| `--no-studio` | skip p2 installation into Studio |

### `palettekit engine`

```
palettekit engine [-h] [--bw-home BW_HOME] [-w WORKSPACE] [--app APP]
                         [--studio-launch] [--port PORT] [--timeout TIMEOUT]
                         [--osgi-command OSGI_COMMAND] [--suite-xml SUITE_XML]
                         [--report-out REPORT_OUT] [--keep]
```

| Argument | Description |
|---|---|
| `--bw-home BW_HOME` |  |
| `-w, --workspace WORKSPACE` | Studio workspace containing .com.tibco.bw.rad/runtime.target |
| `--app APP` | BW project directory (repeatable) |
| `--studio-launch` | reuse the launch configuration Studio generated for this workspace |
| `--port PORT` |  |
| `--timeout TIMEOUT` |  |
| `--osgi-command OSGI_COMMAND` | OSGi command to run after startup (repeatable) |
| `--suite-xml SUITE_XML` | BW test suite XML posted to /bwut/tests/runtest |
| `--report-out REPORT_OUT` | write the test report to this file |
| `--keep` | leave the engine running |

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
| `--bw-home BW_HOME` |  |
| `--interval INTERVAL` |  |
| `--once` | run one build/install cycle and exit |
| `--no-emf-codegen` |  |
| `--jobs JOBS` | parallel EMF codegen jobs |

### `palettekit uninstall`

```
palettekit uninstall [-h] [-d DESCRIPTOR] [-o OUT] [--bw-home BW_HOME]
                            [--no-studio] [--purge]
```

| Argument | Description |
|---|---|
| `-d, --descriptor DESCRIPTOR` | path to palette.yaml |
| `-o, --out OUT` | output directory |
| `--bw-home BW_HOME` |  |
| `--no-studio` | skip p2 removal from Studio |
| `--purge` | also delete the palette files |

### `palettekit init`

```
palettekit init [-h] [--name NAME] [--package PACKAGE] directory
```

| Argument | Description |
|---|---|
| `directory` |  |

| Argument | Description |
|---|---|
| `--name NAME` |  |
| `--package PACKAGE` |  |

### `palettekit doctor`

```
palettekit doctor [-h] [--bw-home BW_HOME]
```

| Argument | Description |
|---|---|
| `--bw-home BW_HOME` |  |

### `palettekit clean`

```
palettekit clean [-h] [-o OUT]
```

| Argument | Description |
|---|---|
| `-o, --out OUT` |  |

### `palettekit reference`

```
palettekit reference [-h]
```

