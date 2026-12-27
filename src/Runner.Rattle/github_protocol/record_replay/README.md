# Which update supplies a timeline field

For one timeline, a group number stands for equality of record GUIDs. A ticket identifies a queued snapshot. The model chooses the supplying snapshot for a requested field. It need not copy paths, issue text, logs or secrets into a proof. The group observations must preserve GUID equality. Tickets are meaningful across the supplied sequence.

[Field selection](../record_modes/README.md) exhausts the record's members. Each row carries the observations relevant to the requested field.

* `defined` means the incoming value is non-null. Empty control ID arrays, empty strings and nullable zero are all defined.
* `count` is the signed count selected for the query. A positive count of two can replace nine. The merge never adds counts.
* `issues` is the list length. A nonempty replacement supplies every issue and its data together. An empty update cannot erase earlier issues.
* `includes_key` says the variables map contains the queried name under the [variable comparer](../wire_names/README.md). Selection by key overlays the entire cloned value and secret flag. An omission cannot remove that key.
* A true `background` flag is sticky.

`batch` first checks whether a fresh record is available. It leaves a failed buffer idle until there is new work for the same timeline. When work arrives, the retry precedes the new rows. The concatenation theorem covers arbitrary splits and all six policies. It equates folding the combined history with starting the second fold at the first result.

The inner optional ticket is absent when the group or queried variable is missing. A present ticket can itself supply a null field. The queue hands non-null cloned records to this operation. The separate helper behavior on a null singleton and malformed objects that fail to clone are outside the sequence domain.
