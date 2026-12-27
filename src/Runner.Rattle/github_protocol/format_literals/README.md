# Format literal boundaries

This is the first pass of the worker's format expression. The [scanner](../format_scan/README.md) produces ordered UTF-16 events. Only an escaped brace, a complete slot or the end of valid input commits pending text. An escaped brace joins the preceding literal in a single charge. Two consecutive escapes are two charges.

The reference must exist before the SDK appends text just before it. For example, with no arguments, a very long literal followed by `{0}` yields a missing index. The same literal followed by `{{{0}` can fail at the earlier escaped brace first. Keeping a pending width of 5,242,868 for all larger widths preserves this ordering. At that width the first fragment alone would consume 10,485,762 bytes.

The proof composes [the worker budget and index selectors](../format_policy/README.md) over arbitrary event streams. It uses the worker template limit. Evaluation of the format expression itself and the enclosing template have separate checks.
