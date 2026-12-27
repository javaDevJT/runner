# Container cleanup

The stop step checks hook mode again. A hook receives the list directly and the provider returns. In direct mode the worker uses the original list order. Every assigned ID gets a removal attempt unless a preceding call throws. A service gets a log request before removal unless the [failure loop](../service_health/README.md) already marked it. The job container never uses this logging branch.

Returned nonzero statuses emit warnings and do not stop traversal. A log exception prevents the corresponding removal and all subsequent work. An exception during removal likewise stops further processing. Ordinary warning output is assumed to succeed. The trace retains skipped commands to distinguish them from successful commands.

After traversal the worker reads the first container's network. An empty list faults before that lookup, and a null network fails argument validation. An empty string passes the non-null check. Network removal can itself fail or warn.

These decisions describe the original post-job step. The production helper currently removes recorded containers in reverse order and performs best-effort cleanup without the same log sequence. It stays separate from this model.
