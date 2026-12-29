# Dequeueing a prefix of each queue

All four readers check the count **after** they have taken an item.
The regular limits are 501 console lines, 11 Actions files, 11 Results
files and 26 timeline records per registered timeline. These are
counts before console grouping or timeline retry merging.

The [entry gate](../dequeue_clock/README.md) distinguishes a skipped
pass from a pass which finds an empty queue. A completed worker does
not begin a fresh regular pass. A shutdown pass ignores completion and
the ordinary caps. It still visits only registered timeline queues.

The prefix equation assumes a finite observed snapshot of available
items. A live producer can append during a dequeue. The model does
not infer a fixed count from an earlier queue length in that case.
