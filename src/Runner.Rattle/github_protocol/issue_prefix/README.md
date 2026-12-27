# Masked issue prefix

`AddIssue` masks the message before taking a prefix of at most 4,096
UTF-16 code units. The first contract specifies the exact prefix for
arbitrary unit lists. A pair can straddle the cutoff. The second
contract calls the worker's shared width scanner with the issue limit.
The induction counts the units represented by its whole scalars and
optional final high surrogate. It proves the minimum of the available
space and the input width at every remaining budget.

Inputs are the masked units or the correct width flags for their
Unicode scalars. The width proof presumes a valid input encoding and
does not choose the UTF-8 representation of an unpaired high surrogate.
The raw unit function also covers unpaired units in its input. No
ellipsis is added. Console previews and step telemetry have their own
limits and handling of split pairs.
