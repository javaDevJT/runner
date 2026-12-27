# Private telemetry from the worker and queue

These are the strings and typed fields accumulated **before** the [job completion masker](../job_telemetry/README.md). They are never an input to the public tracing surface in these models.

| Source | Condition and content |
| --- | --- |
| Deprecated commands | One message per command kind, independent of the warning flag. The seen bit is for the selected command. A rejected name still counts. |
| Invalid stop token | The action command manager records the value even when the override permits the stop. The caller supplies the token's UTF-16 length and registration observations. |
| Setup | A nonempty detail in an `_internal_` group goes to telemetry only. The match uses the observed ten-character prefix. The model handles the marker's ASCII case variants. |
| Debugger | A setup result includes a reason or exception type. A later tunnel disconnect has a separate message when the job and list still exist. |
| Action preparation | Every attempted resolution or download ends with compact operation and result fields. Failure uses the CLR exception's type name. A cache hit can contribute an additional message. |
| Queue shutdown | The timing comparison needs the Results client and the ordinary upload route. A shutdown exception prevents the merge. |

A successful directory symlink returns before either cache flag is set. The archive path later distinguishes having a configured directory from successfully copying a file. One successful copy can therefore yield different flags from a successful link.

The action model separates the two fields and the prefix around their compact JSON. It assumes a correct formatter. Group prefix extraction, token lookup, service observations, formatted file sizes, stopwatch values and interleaving of callers remain outside the proofs.
