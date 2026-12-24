# Process snapshots around a job

A fresh job extension assigns a GUID-based tracking string. Unless
`process.clean` parses as false, it sets `RUNNER_TRACKING_ID` and takes
an initial snapshot before steps start. The PID and process name form
one key. Inaccessible processes and empty names are omitted. Membership
uses ordinal comparison ignoring case.

The final snapshot omits the current worker from inspection and skips
existing pairs. This rule observes no start time. A reused PID with a
different name can therefore qualify. A missing marker or a failed read
does not request termination. A matching marker authorizes an attempt,
and failure on one process does not end the loop.

The proofs accept GUID and decimal PID renderings, snapshot order,
case-insensitive membership and the marker comparison as observations.
They describe the original runner. The [native policy](../process_policy/README.md)
has separate ownership and liveness requirements. No theorem here
promises an operating-system signal was delivered.
