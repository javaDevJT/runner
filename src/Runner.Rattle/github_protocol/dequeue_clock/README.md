# Time between dequeue passes

Each consumer starts a normal pass only if the completion signal is
absent at loop entry. If the signal arrives during a pass, that pass
finishes and waits its scheduled delay before observing completion.
These are delays after work, so they do not guarantee a wall-clock
rate when a send takes time.

| Consumer | Normal delay |
| --- | --- |
| Live console, iterations 1 through 240 | 250 ms |
| Live console, later iterations | 500 ms |
| Timelines | 500 ms |
| Actions or Results files | 1,000 ms |

An empty console pass still counts. The preincrement disables the fast
interval on pass 241. The model accepts the number of prior passes and
projects the source counter, which then stays at 241.

After the [join](../queue_shutdown/README.md) the worker forces each
consumer to enter once. A [timeline pass](../timeline_pass/README.md)
can request another immediate pass for a new sub-timeline. No forced
pass schedules a delay. The model assumes the work in the pass reached
its continuation and makes no assertion about network latency.
