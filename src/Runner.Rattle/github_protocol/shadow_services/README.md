# Service comparison order

After checking list presence and length, the workflow comparison
delegate walks the two service lists in parallel. A name difference
wins over a [container difference](../shadow_container/README.md)
at the same position. A container difference at an earlier position
wins over any later difference. Interchanging two distinct names is
observable even if both service definitions are otherwise identical.

The paired rows are supplied in positional order after zip. Their
first component names the source position. On the equal-count path
the model assumes a complete zip of the two lists. With unequal counts
it does not use any paired values.
