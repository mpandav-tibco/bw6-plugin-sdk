# sr-packs-all fixture

`examples/sr-packs` is a pack of shared-resource descriptor fragments, not a
palette: it has no `palette.yaml`, so it cannot be built or installed by itself.
This fixture exists only so the Studio UI validation (`SrPacksUiTest`) can
install one palette that refs **all eight** fragments and render each of them as
a real Shared Resource editor in Studio.

- `palette.yaml` refs every file under
  `examples/sr-packs/sharedresources/` with relative `ref:` paths and adds one
  trivial sync activity (`Ping`) so the descriptor validates and builds.
- Nothing here ships: it is test scaffolding under `tools/qa-studio-ui-macos/`,
  not an example and not part of the SDK.

Build/install (under the Studio lock) and generate the demo workspace:

```
tools/qa-studio-ui-macos/with-lock.sh ./bin/palettekit build \
  -d tools/qa-studio-ui-macos/fixtures/sr-packs-all/palette.yaml \
  -o tools/qa-studio-ui-macos/fixtures/sr-packs-all/build \
  --bw-home <BW_HOME> --no-install
tools/qa-studio-ui-macos/with-lock.sh ./bin/palettekit uninstall \
  -d tools/qa-studio-ui-macos/fixtures/sr-packs-all/palette.yaml \
  -o tools/qa-studio-ui-macos/fixtures/sr-packs-all/build \
  --bw-home <BW_HOME>
tools/qa-studio-ui-macos/with-lock.sh ./bin/palettekit install \
  -d tools/qa-studio-ui-macos/fixtures/sr-packs-all/palette.yaml \
  -o tools/qa-studio-ui-macos/fixtures/sr-packs-all/build \
  --bw-home <BW_HOME>
./bin/palettekit test \
  -d tools/qa-studio-ui-macos/fixtures/sr-packs-all/palette.yaml \
  -o tools/qa-studio-ui-macos/fixtures/sr-packs-all/build \
  --bw-home <BW_HOME> --generate-demo --force
```
