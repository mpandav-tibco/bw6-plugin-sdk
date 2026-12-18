# Async Activity

An asynchronous activity, `SubmitJob`: it starts work, hands control back
immediately, and lets the process resume later when the work finishes.

**What it shows:** `kind: async`, the `complete` / `setPending` /
`postExecute` lifecycle, and how the async callback resumes the process.

The full walkthrough is in the repository:
[examples/async-activity](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/async-activity).

[Back to examples](index.md)

![SubmitJob in real Studio.](../assets/example-async-activity.png)

*SubmitJob in real Studio.*
