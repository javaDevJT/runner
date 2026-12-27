# Authentication migration queue

The [event sender](../migration_sender/README.md) supplies a timestamped entry. Every identifier in the trace stands for an entire entry. No credential, claim value or trace text is required to prove delivery order.

The reporter loads settings once. A thrown load faults the task. A returned null setting would discard dequeued entries. The ordinary loader requires an already configured runner. The initial wait takes 60 seconds. Both a normal return and a caught cancellation of this wait enter the inner drain. A successful dequeue issues the update-state PUT when settings are available. Every attempt has its own 30-second timeout. An exception appends the same item to the tail, behind any entry that arrived during the call.

An observation advances one program point, enqueues a new item, or latches cancellation. The success bit is read only at the end of a send. `Spacing` tests the cancellation flag before a possible 10-second delay, even for the last dequeued entry. Only an empty dequeue reaches the outer loop's stop test. Late arrivals represent events already admitted by the subscription.

The composition theorem lets a reviewer cut an arbitrary finite trace at any boundary. In particular, `retry_after_stop` exhibits a cycle for one perpetually failing item after cancellation. Cancellation can bypass every pacing delay in that cycle. The model makes no eventual completion or scheduling guarantee. Preserving that failure mode in a replacement requires a separate reliability decision.
