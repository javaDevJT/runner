# Condition trace and skipped steps

Each ticket identifies one successful AppendLine, including its final
newline. The [trace proof](proofs/Lib.antt) shows that combining two
segments of a writer's history preserves their order. Only Info enters
the buffer, independently of debug visibility.

A false top-level condition with no evaluation exception passes the
initial writer's complete text as the result code. A shutdown observed
before evaluation therefore supplies an empty string. An absent
argument is a separate case. The composite handler sets the conclusion
without this argument, and cancellation retests have a different writer.

The [model](src/lib.rt) tracks a decision and opaque identifiers.
A trace may be sensitive. This model does not publish any trace.
