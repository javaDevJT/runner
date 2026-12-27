# One startup release across a renewal history

The proof counts releases over every finite sequence of completed
renewal attempts. Starting from an empty lease, the count stays at
zero or one. This is an invariant of the loop, independent of the
length of the supplied trace.

An active state stores the last real expiry and an error count. A
renewal with a readable time saves that time and resets the count.
A generic retry preserves the old time. A typed stop or exhausted
budget ends the loop normally. An exception in the failure handler
ends it with a fault. Subsequent observations cannot revive either
terminal state.

Each row carries a typed stop flag, a three-way await observation,
an optional decoded expiry, a UTC clock reading in 100 ns ticks and
a random sample. A trace records completed calls in order. It
does not require fairness or determine when a host schedules them.

The count groups five or more prior errors together. The
`same_delay` theorem checks the grouping for every native count and
sample. `debt` also proves zero is preserved, so a recovery cannot
lose the direct timeout reset. As in the [source decision](../lease_policy/README.md),
the comparison to C# assumes a nonnegative counter before signed
integer overflow. The grouping is specific to the renewal loop.
It does not bound the number of post-grant failures.
