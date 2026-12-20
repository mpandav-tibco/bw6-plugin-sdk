# sr-packs-all fixture

`examples/sr-packs` is a pack of shared-resource descriptor fragments, not a
palette: it has no `palette.yaml`, so it cannot be built or installed by itself.
This fixture exists only so the Studio UI validation (`SrPacksUiTest`) can
install one palette that refs **all eight** fragments and render each of them as
a real Shared Resource editor in Studio.

- `palette.yaml` refs every file under
  `examples/sr-packs/sharedresources/` with relative `ref:` paths and adds one
  trivial sync activity (`Ping`) so the descriptor validates and builds.
- Nothing here ships: it is test scaffolding under
  `tools/qa-studio-ui-windows/`, not an example and not part of the SDK.

The Windows sweep harness builds, installs, generates the demo workspace and
runs `SrPacksUiTest` for this fixture:

```powershell
python tools/qa-studio-ui-windows/sweep.py --bw-home <BW_HOME> --only sr-packs
```

