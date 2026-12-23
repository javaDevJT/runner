# Diagnostic attachment queues

The parent job context first queues the JSON metadata and then the ZIP for the timeline. The third call submits the same ZIP to Results. The worker checks file existence again on that call, even with the Results client disabled. A later validation error leaves earlier queue entries in place. All three requests keep the source.

The two timeline entries use `DistributedTask.Core.DiagnosticLog`. A Results-only job still enqueues them before its upload handler skips the legacy call. The Results entry uses `Results.Core.DiagnosticLog` and carries both first-block and finalize flags, with zero lines. Enqueue and dispatch each observe client readiness.

The [Results request](../routes/README.md) uses the plan and job backend IDs to ask for a signed diagnostic URL. The [transfer](../uploads/README.md) rejects a null response or URL. It uses a single blob via SDK or a direct block PUT. Completion ends at storage. There is no subsequent log metadata call. The queue sequence assumes no separate enqueue exceptions after validation.
