# Package catalog requests

An update without a target asks for the first package and its token.
An exact target is a route value and has no top query field. The worker
has a separate advisory request when updates are disabled. It asks for
up to five versions through the job endpoint and excludes tokens.
The same VSS table supplies all three requests.

The advisory sorts received packages before comparing. Legacy selection
uses the first row as received. `candidate` models the distinction
between a normal absence and a null row at the head of a nonempty list.
Typed deserialization, numeric conversion of package fields and server
ordering are observations.
