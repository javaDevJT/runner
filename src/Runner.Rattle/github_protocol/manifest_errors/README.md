# Manifest error collection

Both readers pass a ten-entry limit and the maximum signed 32-bit message length to the error collection. Each input row supplies the message and the full exception rendering for the same observation. Plain validation errors supply the same text twice. An exception contributes its own row, then each inner exception in order, after any earlier validation errors. The new parser uses the message. The legacy parser uses the full rendering, which can already include details of inner exceptions.

The loop theorem covers any finite sequence. Appending the exception chain to a prior list gives the same result as collecting the two in succession. Once ten messages are present, no suffix can change the result. An empty error message still consumes a slot. Every retained message reaches the execution context before the [final load decision](../manifest_failure/README.md) when reporting itself succeeds.

The observations assume the usual finite exception chain and successful host formatting. These are pre-mask values in the C# reference. The proof does not authorize uploading unfiltered messages or stack traces from the Linux worker. Comparison across readers, masking and issue serialization take place at separate boundaries.
