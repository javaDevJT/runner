# Diagnostic metadata

The job finalizer creates a child context named `Complete job`. Diagnostic metadata reads that child's result after output and environment URL evaluation, before completion supplies a default success. When neither evaluator throws, the usual value is `Unknown`, even if an earlier step already failed. An evaluator exception sets the child to `Failed` while the job can retain an earlier cancellation. Filtering empty or masked output is separate from an evaluation exception.

The six [VSS data members](../queue_fields/README.md) include defaults. Agent name, 64-bit unsigned agent ID and signed pool ID come from settings. The phase stays unsanitized. The file name contains only the ZIP name. The phase result uses the enum display spelling. The finalizer writes this separate JSON file after creating the ZIP.
