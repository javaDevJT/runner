# Context paths and collection identity

The verified [production selector](../../syntax_rules/src/lib.rt) compares
paths of resolved slots. A bound context starts with its root slot. Each
direct dictionary or array access adds the slot used in that parent.
A newly constructed collection such as a `fromJSON` result has no shared
root. Each call producing a filtered array has a fresh wrapper.

This representation assumes immutable, tree-shaped context data for one
evaluation. Within it, distinct paths name distinct collection instances.
An alias introduced outside the context tree would require separate
identity tracking.

The proofs show that an accepted direct equality implies identical slot
lists. An array's member consumes exactly one more slot. For filters, the
[projection proof](../filter_path/README.md) also checks every selected
slot. Depth alone cannot demonstrate membership. A fresh wrapper can
contain references to the original collections even though it compares
unequal to every independently constructed wrapper.

The caller is responsible for the path of each live value, the resolved
keys at each parent and the direct array type check. Numeric array bounds
and the decision to evaluate a key are [separate](../index_demand/README.md).
