# Results file dispatch

The queue tests readiness at admission and again inside each selected
upload handler. [File classification](../log_dispatch/README.md)
compares known ASCII attachment names without regard to case. For a log,
only equality between the record GUID and the job's timeline record GUID
chooses the job handler. Here GUIDs have their canonical string form.
Step summaries always have a step ID. Diagnostic uploads never do.

A queue that starts disabled can still attempt to delete a file on
request. A file already admitted is kept if the client is disabled
before delivery or if the type is unknown. An enabled queue with a
missing client object reaches a throwing call. A successful handler can
request deletion, which is best effort even then.

The first network action for a submitted file is its own
[signed URL request](../uploads/README.md). The diagnostic and job-log
routes both omit the step but have distinct operations. The selection
assumes argument construction succeeded. The readiness observations
may differ. They express a single observed interleaving of queue and
uploader activity and impose no synchronization on the original code.
