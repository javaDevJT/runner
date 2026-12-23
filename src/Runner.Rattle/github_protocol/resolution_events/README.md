# Resolution and download telemetry

The worker counts **outer operations**. One call can make zero, one or
several HTTP attempts. It appends one General record in its `finally`
block. The successful message contains only the operation and result.
For example, resolution produces the following string before masking.

```text
resolve_download_actions_telemetry:{"operation":"resolve_actions","result":"succeeded"}
```

The batch switch combines the job variable `actions_batch_action_resolution`
with `ACTIONS_BATCH_ACTION_RESOLUTION`. For each group, `Key` takes two
ordinal lookup observations. The first means this preparation previously
resolved the key. The second means the current group has a duplicate.
The [group proof](proofs/Lib.antt) covers all finite sequences of such
observations. The key is the repository name and ref. The first path wins.

| Source observation | Immediate result | Record |
| --- | --- | --- |
| No repository actions | No lookup | None |
| Only local actions, legacy preparation | Empty lookup without HTTP | Resolution success |
| Batch preparation with no new keys | Skip the call | None |
| Lookup key throws | Abort | Only legacy preparation has entered the call |
| Missing download info after resolution | Abort before the download | No download record |
| Existing watermark | Skip the transfer | Download success |
| Failed intermediate resolution attempt | Retry inside the call | None yet |

The [error selector](../actions/README.md) distinguishes rethrow from
wrapping. A cancellation bypasses wrapping. On a wrapped failure the
message carries `FailedToResolveActionDownloadInfoException`. Other
failures use the simple exception type supplied by the caller. The
exception text, repository, token and URL are absent from this projection.
Archive cache messages have a [separate format](../telemetry_inputs/README.md).

The selector takes resolved lookup facts and validated arguments. The
caller supplies exceptions originating outside the inner retry block,
host formatting for arbitrary exception class names and the outcome of
[completion masking](../job_telemetry/README.md).
