# Active problem matcher order

The manager subscribes before it constructs its array from the [committed registry](../matcher_registry/README.md). A fresh manager starts in root order. The existing manager processes each event separately, prepending an active definition and retaining only rows of other owners. Adding A then B therefore gives B then A in a current listener and A then B in the root. Both precede the surviving older rows.

One row here pairs a normalized owner identity with an instance identity assigned by the listener. Constructor failure leaves the earlier snapshot in place and interrupts the current group. A removal event supplies no patterns. It removes by owner without constructing a new instance. The trace covers invocations actually delivered to one subscriber. It assumes the caller supplies fresh object identities for newly created matchers.

When [matching a line](../matcher_output/README.md) times out three times, the manager removes that object by reference from its current array. A replacement sharing the same owner survives. The root and independent listeners retain their own entries. The line loop still uses its original snapshot. A successful disposal unsubscribes. A thrown unsubscribe is ignored.

This models the original .NET lifetime and per-instance timeouts. The shipped worker uses a bounded Node process for a batch of captures. That process timeout does not establish the original per-matcher behavior.
