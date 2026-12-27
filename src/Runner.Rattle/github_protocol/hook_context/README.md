# Publishing container hook state

After a successful [prepare reply](../hook_execution/README.md), the worker
saves a non-null state object before updating job and service fields. A
later error can leave observable changes. For a service-only job a
non-null job-container ID is assigned to the expression context before
the missing job container causes failure. That stops the network write.

The service loop pairs replies and declarations by position. The loop
invariant accounts for the published prefix and every unread row. The
first count is successful context assignments, including replacements.
The second is the number of service objects with ID and network writes.
It can exceed the first by one on a row error.

| First condition | Consequence |
| --- | --- |
| Missing context | No writes. The saved state still survives. |
| Fewer replies than declarations | Only the supplied prefix changes. |
| Extra reply | Stop before reading fields from the extra row. |
| Null service row | Stop before writing this row. |
| Missing port dictionary | The row's ID and network are already written. |
| Null declared alias | Port mappings have also been processed, but the context assignment fails. |

A published alias comes from the declaration. An existing key matched
by the host's ordinal ignore-case lookup retains its spelling. A null
string reads as empty in a string context. The model uses typed reply
observations. It does not validate raw JSON, assign scheduling order or
assert that a malformed alias can arise from a normal workflow.
