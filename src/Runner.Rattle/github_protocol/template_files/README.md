# Source files in a job and an action manifest

The worker copies the job's file list into global state. Each evaluator
seeds its own file table in that order. The local dictionary uses
ordinal-ignore-case lookup. A new key gets the next one-based ID and
the first spelling is kept. A repeated key consumes no additional
[template storage](../template_size/README.md).

For example, an incoming global list of `["a.yml", "A.yml"]` has length
two but supplies only one distinct local key. A new action file receives
ID two. The action loader appends to the global list only if this ID
exceeds the global count. In this case the global list stays unchanged.
The proof checks this boundary for arbitrary counts.

Registering a new entry happens before charging bytes. A failed charge
prevents publication. The arithmetic models the configured worker
contexts without a parent and representable positive IDs. The caller
supplies prior lookup, UTF-16 lengths and the directory containment test.
The path operation here produces a diagnostic name. It cannot authorize
file access or change a file on disk.
