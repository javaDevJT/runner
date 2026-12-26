# Direct recovery after a worker crash

After classifying the [captured diagnostics](../crash_capture/README.md), the listener initializes the job's service connection. A connection failure prevents both direct repairs. The four outputs of `calls` describe attempted operations, independent of SDK transport retries.

1. The legacy path reads the job timeline with records included. It selects the first matching job GUID with the exact case-sensitive record type `Job`. A null element throws during the predicate and the surrounding helper catches it.
2. Given a usable record, the helper increments its error count, appends an error issue, sets the result to failed and the state to completed. It passes one updated record through the [VSS collection wrapper](../vss_shape/README.md) to the PATCH endpoint. All other fields of that object are retained subject to their [serializer rules](../record_modes/README.md).
3. If the worker text contained the I/O exception marker, the listener attempts a forced plan event even if the helper caught a GET or PATCH error. This event does not pass through the worker's plan-version gate.
4. A Run Service job uses the direct failed completion with an optional annotation. No legacy timeline read or write occurs.

This repair appends an issue directly, bypassing the worker's normal issue cap and queued merge rule. `increment` models the default unchecked C# Int32 operation. `status` gives the three enum declarations in issue, result and state order. `tag` distinguishes the crash metadata from the Results upload warning.

The [queue warning](../timeline_pass/README.md) starts a different record with a fixed ID. `warning` takes the already masked text, with the SDK's prefix and issue type. These operation models say nothing about whether the server accepts the writes or how it applies a partial update.
