# Root problem matcher registry

A [matcher command](../matcher_commands/README.md) can reach the registry only after the required argument and validation checks. A row contains an identity for the owner under .NET ordinal case-insensitive comparison and a distinct identity for the full definition, including exact spelling. The owner comparison itself is an input. Added definitions have already passed group validation.

Addition places the entire new group first in source order and preserves each old row whose owner was absent from the new group. Removal partitions the old list in its own order. Repeated or missing requests cannot cause additional removal notifications. A removal callback names the old owner and carries no patterns.

The root assigns its new array before invoking subscribers. The second list returned by `commit` supplies the event order. `notify` observes the next synchronous callback after a successfully delivered prefix. No subscribers means a null delegate call at this pin. An exception can fail the command after the registry has changed. The proof covers this ordering and treats subscriber behavior as observed. A late subscriber initializes from the committed root even if earlier notifications failed.
