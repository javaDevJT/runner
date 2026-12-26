# Timeline field selection

A queued update clones its record. For a multi-record batch, the first record with a given GUID supplies the starting fields. Later records with that GUID use the policies below. The kind of update follows the C# merge code. The serialized field name and omission rule come separately from the [timeline declarations](../timeline_fields/README.md).

| Later update | C# fields |
| --- | --- |
| Keep the first observation | `Id`, `TimelineId`, `ParentId`, `ChangeId`, `LastModified`, `Order`, `Location`, `Attempt`, `Identifier`, `AgentPlatform`, `PreviousAttempts` |
| Take every non-null value, including an empty string, array or nullable zero | `CurrentOperation`, `Details`, `FinishTime`, `Log`, `Name`, `RefName`, `PercentComplete`, `RecordType`, `Result`, `ResultCode`, `StartTime`, `State`, `WorkerName`, `BackgroundControlType`, `BackgroundControlStepIds`, `ParallelGroupId` |
| Take a strictly positive count, which can lower the previous count | `ErrorCount`, `WarningCount`, `NoticeCount` |
| Replace the entire list only if nonempty | `Issues` |
| Replace each supplied value by key, leaving other keys intact | `Variables` |
| Preserve true once seen | `IsBackground` |

`Id` is the grouping key. `TimelineId` is used for routing and has no JSON member. `RecordType` is named `type`. The queue sees initialized lists and dictionaries. For example, an empty issues list can be serialized on the first record even though an empty later list cannot clear it.

Cloning here means the observed values at enqueue time. The C# clone copies the background control array reference and appends history references. No deep immutability or ordering among distinct record IDs is asserted.
