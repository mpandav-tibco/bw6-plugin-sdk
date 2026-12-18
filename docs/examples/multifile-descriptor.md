# Multi-file Descriptor

Split a large descriptor across files with `ref:`. The main `palette.yaml` is a
short manifest; each activity and shared resource lives in its own YAML file,
and one referenced file even lives in another example's folder.

**What it shows:** descriptor composition, shared-resource fragments and
per-activity files.

The full walkthrough is in the repository:
[examples/multifile-descriptor](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/multifile-descriptor).

[Back to examples](index.md)

![CallApi in real Studio.](../assets/example-multifile-descriptor.png)

*CallApi in real Studio.*
