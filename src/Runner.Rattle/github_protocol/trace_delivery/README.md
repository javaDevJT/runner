# From step completion to a timeline update

A snapshot ticket identifies a whole assigned row. The first matching
row supplies the original value even if its field is null. A later
non-null field wins. The [buffered batch](../record_replay/README.md)
therefore supplies the ticket for an empty result code if a following
snapshot lacks a result code. A batch with no matching GUID is different
from no scheduled batch.

The [field proof](proofs/Lib.antt) binds the declared member spelling
and default policy. It is limited to the timeline route. It neither
renders trace text nor asserts that Results or Run Service completion
carries the same field.
