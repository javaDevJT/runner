# Unwrapping a VSS error

The [origin selector](src/lib.rt) uses the receiving client's exact
[translation dictionary](../exception_keys/README.md) and the ordered
[name lookups](../exception_names/README.md). A key hit caches the type
and attempts activation with the message and unwrapped child. Failure
does not reset the cache.

Reflection then searches for an instance constructor, including nonpublic
ones. It tries the first match once, in this order.

1. The wrapped envelope, including its unwrapped child.
2. The message and the unwrapped child.
3. The message alone.
4. No arguments.

These are observed reflection matches. The
[class index](../exception_keys/classes.tsv) gives the declared signatures.
Of the 223 classes, 182 declare the message and exception pair, 16 more
match the message alone, 13 more declare a parameterless constructor,
and 12 have none of these exact signatures. Five of the classes are
abstract. Actual invocation success is a separate input. Among the
eleven [listener identities](../exception_policy/README.md), only the
shared access-check class needs the message-only fallback.

The [chain proof](proofs/Invariants.antt) covers arbitrary finite input
ordered from the innermost envelope to the outermost. Each frame records
which child was available and which object, if any, was made. An outer
constructor is free to omit the child. The first two argument forms
expose it in different ways. Decoder failures and CLR invocation results
come from the host.

A typed VSS instance receives the event ID and error code. A nonempty
message can then produce a plain service exception if no instance was
constructed. That fallback misses the code transfer. Nonempty help and
stack values can still apply. The stack field must exist and be
nonpublic and nonstatic.

Custom values require exact runtime type equality. Only the access-check
class in this SDK index declares eligible properties. The wire dictionary
keys retain CLR casing. The JSON conversion and assignment outcomes are
independent for each property, including private setters. An exception
while restoring one value does not end the remaining attempts.
