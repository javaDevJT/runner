# Which dispatcher owns a job

The [listener](sources.tsv) uses a queue of job IDs and a separate map of these IDs to dispatchers. A dispatch, update wait or shutdown takes at most one queued ID. A missing entry consumes that ID. Cancellation instead looks up the supplied job ID directly.

On a new request the dispatcher takes the previous ID before reading the optional orchestration claim. Duplicate system endpoints or a thrown token read can therefore leave the queue shorter. A missing endpoint or token simply omits this header. The [lease proof](../leases/README.md) checks which claim supplies the header and where it is sent.

The new task starts before the map insertion. The map can change during that interval. If the job ID is already present, the previous handle remains registered and the listener still enqueues the ID. The proof represents GUIDs and dispatcher objects by equality-preserving handles. Each table observation has unique keys. Its order has no meaning.

The Busy field is written on entry and in the outer finally. Each write can affect the [next listener action](../lifecycle/README.md) and notify a subscribed listener. The field is a Boolean, so the proof does not infer a count of running tasks. The model assumes individual queue and dictionary operations complete normally. Task execution, races, JWT decoding and status callback delivery are observations.
