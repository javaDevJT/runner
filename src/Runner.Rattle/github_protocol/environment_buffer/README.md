# Background environment publication

For the valid, accepted pairs from `set-env` and `GITHUB_ENV`, the same
execution context owns both writes. A background main step gets a fresh
pending dictionary. Creating a pre action or an embedded child uses the
default foreground setting. The caller supplies the child kind and
whether the [coordinator](../background_run/README.md) reached the flush.

[Environment writes](src/lib.rt) use the [dictionary fold](../step_dictionary/README.md)
with two comparers. The pending map uses ordinal case-insensitive keys.
The job's environment and the Linux expression context each use exact
keys. A later assignment to the same pending key replaces only its
value. The proofs assume enumeration in first-insertion order and
faithful IDs for exact names, case classes and values. There are no
deletions. The native index proof covers the ASCII fold, with no claim
about agreement on non-ASCII case pairs.

| Observed writes | Immediate Linux map | Pending map | After flush into an empty map |
| --- | --- | --- | --- |
| `A=1`, `a=2`, `A=3` | `A=3`, `a=2` | `A=3` | `A=3` |

The [concatenation theorem](proofs/Lib.antt) permits any split between
sources or batches. A flush leaves the pending map intact. Repeating a
flush can overwrite an intervening write to the retained spelling. This
is a conditional statement about the observed calls. Cancellation, task
faults and races can prevent the next call. The model does not schedule
threads, validate the host environment or prove the runtime's storage
and synchronization.
