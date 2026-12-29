# From session validation to the next listener action

A typed token request error first passes [the credential gate](../validation_route/README.md).
An attempted probe can throw, return a deleted-client code, or leave the
original exception active. Other secondary codes never replace the
first error for retry classification. The clock check uses the case-sensitive
message fragment `Current server time is` from that first error.

The output pairs an attempted-probe bit with an optional
[session action](../sessions/README.md). The missing action represents an
exception escaping the catch. The [examples](proofs/Lib.antt) cover expiry
of the clock budget, mismatched error codes and each listener's treatment
of a non-server OAuth error.
