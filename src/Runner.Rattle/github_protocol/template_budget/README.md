# Local template budget counters

The worker creates workflow readers with a depth limit of 50 and
action manifest readers with a limit of 100. Both use one million
events and ten MiB of template memory by default. These limits cover
template evaluation. Separate counters govern expression evaluation
and local Linux resources.

The SDK uses the previous depth or event count to test entry. It checks
the byte limit after a checked Int32 addition. Reaching the limit is
allowed. A representable excess has already changed the local counter
when the reader throws. Integer overflow fails earlier.

A successful reservation can be refunded exactly. Two consecutive
successful reservations equal a single reservation for their sum.
These statements concern nonnegative charges on one local counter.
An optional outer memory counter and caller overrides are separate.
