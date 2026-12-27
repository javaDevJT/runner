# Read-only artifact list

Before a step, the enabled worker publishes one compact UTF-8 JSON object without a byte-order mark. Its fields are `version` then `subjects`. Version is the number 1. Each subject carries `name`, `digest` and `kind` in that order. Kind is `file` or `oci`. [Ordinal name order](../subject_order/README.md) determines array position. The host supplies the Unicode scalar view of each valid name. JSON escaping and physical I/O remain host operations.

A missing dictionary produces an empty array. Disabled population leaves the initialized file alone. A write failure warns and has no successful publication. Editing this file has no effect on the next list.

The `next_step` contract composes [declaration history](../subject_history/README.md), summary output and subsequent list visibility if another step starts. For two entries named `a` with different digests, the second conflicts, no summary prints and the next list still contains one entry. A syntax error on the second row prevents either insertion.
