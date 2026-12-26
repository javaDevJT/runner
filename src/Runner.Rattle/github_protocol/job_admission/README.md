# When the forward queue is released

The [original runner](sources.tsv) resolves and prepares actions inside
`InitializeJob`. That method constructs a started-hook **step** when
configured. It does not execute the script during preparation.
Resolution failure can therefore prevent even the operator hook from
running. A cancellation exception is classified as cancellation only
if the job token was canceled. Other exceptions fail the job.

The [release proof](proofs/Lib.antt) covers every proposed forward queue
on a preparation exception. A later setup failure also short-circuits
the optional [job record wait](../publication/README.md). A nonempty
OIDC URL permits waiting for the record notification or the one-second
timeout. The resulting [queue](../job_setup/README.md) is observable
only on successful release. A released empty queue is a different
outcome from a pending wait.

The model starts after the working directory and initial contexts are
ready. It assumes the observed exceptions, cancellation and task
completion states. It does not predict scheduler latency, assert that
a job record actually reached GitHub or execute an operator script.
