# Explicit progress updates

The pinned worker initializes the timeline percentage to zero and sets
it to 100 when completing the context. Its separate `Progress` method
is exposed on the worker interface. The source inventory finds no
ordinary call to it. This contract covers its behavior if invoked.

An invalid percentage throws before any write. A valid percentage
updates the current operation first. If the old percentage is missing,
reading it then throws without a queue call. Otherwise, the worker
keeps the greater percentage and submits a main-timeline snapshot
even when progress did not advance. An empty operation is distinct
from a null operation. The operation token names its observed value.
The proof assumes the queue call itself can execute.
