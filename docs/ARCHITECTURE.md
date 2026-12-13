# Architecture

## Pipeline

```
palette.yaml
   │
   ▼
descriptor.py  ──►  generator.py  ──►  build/workspace/
                       │                  design / model / runtime
                       │                  plugins + features
                       │
                       ▼
                  schema.py            XSD for input / output / fault
   │
   ▼
build.py
   ├─ compile with the JDK shipped in BW6
   ├─ jar bundles and features
   ├─ publish p2 repo (Eclipse FeaturesAndBundlesPublisher)
   └─ assemble palette
        design/  runtime/  p2repos/  lib/bwextension.ini
   │
   ▼
install
   ├─ copy to <BW_HOME>/bw/palettes/<name>/<version>/
   ├─ write <BW_HOME>/bw/6.12/ext/palettes/<pkg>.<name>.link
   ├─ p2 uninstall previous version + p2 install new version
   └─ run BW's setup-bwthor-launch Ant target
   │
   ▼
Business Studio (design time)  +  BW app node (runtime)
```

## Modules

| Module | Responsibility |
|---|---|
| `palettekit/descriptor.py` | parse and validate `palette.yaml` into dataclasses |
| `palettekit/schema.py` | generate the activity XSD from field definitions |
| `palettekit/generator.py` | render the Eclipse project tree from templates, relocate Java sources by package, generate icons and the XSD |
| `palettekit/sdk_generator.py` | merge per-activity renders into one multi-activity palette workspace |
| `palettekit/build.py` | javac, jar, p2 publish, palette assembly, p2 install/uninstall, target refresh |
| `palettekit/verify.py` | fail-fast checks for known BW integration traps |
| `palettekit/plan.py` | human-readable generation plan for a descriptor |
| `palettekit/doctor.py` | BW/Studio installation preflight checks |
| `palettekit/bwinstall.py` | locate BW/Studio directories inside a TIBCO home |
| `palettekit/scaffold.py` | create a starter descriptor/project |
| `palettekit/manifest.py` | OSGi manifest read/merge/write helpers |
| `palettekit/engine.py` | headless BW engine launch/config/test orchestration |
| `palettekit/cli.py` | CLI entrypoint (`init`, `doctor`, `plan`, `generate`, `build`, `install`, `uninstall`, `dev`, `engine`, `clean`) |

## Generated projects

For palette `com.acme.bw.demotools` / activity `PriceOrder`:

```
com.acme.bw.demotools.palette.demotools.design
com.acme.bw.demotools.palette.demotools.model
com.acme.bw.demotools.palette.demotools.runtime
com.acme.bw.demotools.palette.demotools.design.feature
com.acme.bw.demotools.palette.demotools.model.feature
com.acme.bw.demotools.palette.demotools.runtime.feature
```

- **design**: palette drawer, activity type, signature, property section, XSD
- **model**: EMF activity configuration model (`ecore`, `genmodel`, generated code)
- **runtime**: activity implementation and SCR component

The model bundle is installed both at design time and at runtime; the runtime
bundle provides the `com.tibco.bw.palette; name=bw.<palette>` capability the BW
module requires.

## Extension points used in Studio

| Bundle | Extension |
|---|---|
| design | `com.tibco.bw.design.Palette`, `ActivityType`, `ActivitySignature`, `ActivityTypeConfigEMF`, `propertySections` |
| model | `org.eclipse.emf.ecore.generated_package`, `com.tibco.bw.model.ActivityIcon` |
| runtime | OSGi SCR component (`OSGI-INF/<activity>.xml`) |

## Where to extend

- new descriptor features -> `descriptor.py` + `docs/DESCRIPTOR.md`
- new generated schema shapes -> `schema.py` + `tests/test_schema.py`
- new integration checks -> `verify.py`
- install/Studio behaviour -> `build.py`
- project scaffolding -> `palettekit/templates/palette/`
