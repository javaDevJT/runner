# Server IDs and service owners

A VSS connection uses its absolute base URL to read the versioned
server map. A lookup miss supplies two empty GUIDs. An old stored row
without an owner has a different meaning, as the SDK fills in the
on-premises service owner. An empty owner in a present service-data
reply gets the same default. A missing service-data object leaves the
previous owner in memory.

The model assigns 0 to the empty GUID and 1 to the on-premises
constant. Other GUIDs have distinct opaque numbers. The reload theorem
covers both adding a new XML row and updating a matching row. An empty
in-memory owner reloads as on-premises in either case, even though
the two writers use different XML representations.

The cache key uses the server ID and, when nonempty, a further owner
component. This is a logical partition. The proof assumes the SDK's
ordinal URL lookup and successful GUID and XML conversion. It makes
no filesystem or cross-process coherence claim.
