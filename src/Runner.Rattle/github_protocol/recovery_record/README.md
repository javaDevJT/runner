# Matching a record from the recovery GET

The source filters a file using the timeline ID returned by the GET.
It then uses `FirstOrDefault` on that timeline's records for the parsed
record ID. A matching record with no log reference needs a new log.
No recovery branch creates a missing timeline record.

`calls` compares the C# branch with the additional Linux check on the
log ID. The C# reference property has signed Int32 type. The Linux
adapter requires a value from 1 to 2,147,483,647 before using a supplied
reference. The model represents a missing or invalid numeric ID by
zero when the reference exists. An out-of-range value cannot be a
decoded SDK Int32. Linux still has to reject it in a raw response.

A missing request in this pair describes one record only. For
[the complete recovery pass](../recovery_spool/README.md), an invalid
existing ID stops later appends and the pending timeline update. A
missing record simply skips that step.

The signed page number accepted by `page` describes collection in the
original dispatcher. The later upload pass can still fail when a page
key is absent. The Linux caller already holds complete job records in
a single spool and does not scan page filenames.
