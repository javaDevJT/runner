# Process exit and reader completion

The SDK starts with two redirected stream readers. Each `End` represents a decrement. `Last` means the second decrement has happened but the final reader has yet to test the waiting flag. `Exit` observes the count. A nonzero count sends the handler to `Arming`, followed by the flag publication and scheduling event `Arm`. A ready completion task allows the invoker to take its final output snapshot.

Splitting both observations matters. If the final reader sees the flag before publication, the timer still releases the invoker. The reverse interleaving completes on that reader. A timer scheduled by the exit callback still runs after a normal drain. Its fallback and completion attempt can occur a second time. Conversely, a timeout can complete the invoker with one or both readers outstanding. These sequences assume interleavings of the modeled reads and writes. They establish no fairness or runtime memory-ordering guarantee.

The effect tuple gives the delay scheduled in milliseconds, a call to the [kill fallback](../process_signals/README.md) and a paired attempt to complete the task and cancel the standard input writer. Only a valid event returns effects. An impossible event rejects the trace. The Linux capture implementation has a separate bounded post-exit read policy.
