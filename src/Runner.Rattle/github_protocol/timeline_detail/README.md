# Nested timeline records

At this pin the worker exposes `UpdateDetailTimelineRecord` but no
ordinary caller was found. This contract describes what the method
would queue. Only the exact record type `Job` is forbidden. A new
timeline first places a reference on the primary row and queues that
snapshot. Then it submits the detail row. The dictionary uses the
record GUID for identity. First insert retains the whole object, and
subsequent updates selectively merge eleven nonnull fields. A supplied
zero, empty string or zero GUID still counts as present.

The [later queue merge](../record_modes/README.md) has its own policy.
For example, the detail dictionary accepts a changed parent or order.
Two submitted snapshots of that GUID may still retain the first
parent or order when the queue combines them.

On context completion the main record goes first. Every existing
detail receives defaults for a missing finish time, percentage and
result, and gets the completed state unconditionally. A detail that
reported 16 percent can consequently finish with 16 percent. The
tokens here stand for observed values, including referenced objects.
Cloning and mutation after handoff are separate observations.
