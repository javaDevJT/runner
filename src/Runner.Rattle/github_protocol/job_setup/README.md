# The forward queue built by InitializeJob

The [source map](sources.tsv) begins with a successful action preparation
result. Its image extension handles retain the order chosen by the
[image grouping rules](../image_groups/README.md). The worker has not
yet run the operator hook or these extensions.

1. A nonempty started-hook path adds `Set up runner` with `always()`.
2. Image steps run under `success()`. If there is a job container or at
   least one service, a single `Initialize containers` step follows. It
   receives the [job first, then services](../container_setup/README.md).
3. Pre-actions with a tracker entry follow in step order. The worker
   adds `Pre ` to the [evaluated pre name](../step_names/README.md).
4. After all pre steps come the original actions and validated controls
   in source order. An [implicit wait](../background_plan/README.md)
   for uncovered background steps comes last when required.

The [proofs](proofs/Lib.antt) compose arbitrary partitions of the image
and declaration lists without sorting or deduplication. Handles identify
rows and can repeat. The pre flag observes the tracker lookup for the
row's action ID. The sequence preserves repeated occurrences without
claiming that repeated references to a mutable runner are independent.
A pre-action keeps its initialization condition. A main action keeps its
own condition. Explicit controls keep their resolved display name.

This is the queue returned after successful initialization. The model
excludes allocation of execution contexts, execution of these entries
and the separate [post stack](../snapshot_preflight/README.md).
Malformed controls can abort initialization before any queue is returned.
