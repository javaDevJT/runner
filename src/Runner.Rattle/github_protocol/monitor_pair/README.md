# When the local monitor differs

The native listener accepts a parsed IPv4 loopback address with a nonzero
port. A connected monitor also needs valid fields for Start. An End guard
exists only after a complete Start write. This narrows the original
monitor's admission and completion conditions.

The [paired model](src/lib.rt) reads each original Send observation and
each native complete-write outcome separately. It uses the
[existing guard model](../record_fields/README.md) for the native End
packet, with an inert PID. It assumes the dispatcher enters the monitored
scope. The [proofs](proofs/Lib.antt) cover the shared successful case,
no connection, and the consequences of a missing token, failed Start
and incomplete End. This describes control flow without constructing
an actual credential or initiating network access.
