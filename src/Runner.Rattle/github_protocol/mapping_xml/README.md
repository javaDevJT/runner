# Reading a saved access mapping

A missing default mapping stops document construction. An empty default
moniker can be written and is rejected on read. These two outcomes differ
from an empty header directory, which passes the field check.

Within each mapping the writer always creates a display element and
omits the service owner. A new client row therefore has the empty GUID.
The examples assume that assigning null to the text of a created XML
element yields empty text. XML parsing itself remains external.

For a matching server URL prefix, a missing mapping directory skips the
path comparison. An explicit empty directory still needs an equal path.
The [paired cases](proofs/Lib.antt) cover both choices and compare
[server row identity](../access_refresh/README.md) with a local reload.
The collision example uses row identifiers from the two input streams
as labels, without assuming object identity survives serialization.
