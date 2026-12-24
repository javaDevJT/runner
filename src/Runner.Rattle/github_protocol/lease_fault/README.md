# When renewal exits with an exception

The pool dispatcher only reads the retry deadline after a first
grant and a generic failure. A typed termination returns directly.
A successful read also avoids the deadline calculation.

There are two ways for the generic handler itself to throw.

* A returned null or a request missing its expiry replaced the old
  value. The trace expression failed first. The catch tries to read
  the same missing value again.
* The await threw before assignment and retained a real expiry.
  Adding five minutes can exceed the last representable tick of
  `DateTime`. The last safe input is 3,155,378,972,999,999,999.
  The next tick is already too late.

The model uses the Gregorian range of 3,652,059 days from year one
through 9999, 86,400 seconds per day and ten million ticks per
second. It assumes decoded UTC times. It does not parse arbitrary
date strings or predict how the host reports a local clock change.

The [join](../lease_join/README.md) follows cancellation of the
worker. A fault suppresses the listener's legacy finish request.
A normal terminal return can send abandoned on old plans. The
`ended` and `abandon` functions classify a loop that has already
stopped. A generic exception with a valid deadline may instead keep
the loop running. The worker can independently have posted a plan
event, which the listener cannot retract.
