# Low disk space warning

The feature switch comes from the Linux job environment. Its name is `runner.diskspace.warning` and unknown switch values keep the feature enabled. The worker looks up a separate variable, `system.runner.lowdiskspacethreshold`, on each visit. A missing or invalid integer ends the task. Zero and negative values keep polling without warning.

The setup context checks available bytes on the root returned for the work directory, dropping any fraction of a MiB. Equality with the threshold leads to another ten-second delay. A smaller value requests one warning and ends monitoring. Finalization cancels a started check. The [proofs](proofs/Lib.antt) cover the one-byte boundary, cancellation and the first terminal observation over arbitrary remaining samples.

The caller supplies the result of Int32 parsing and a nonnegative drive reading. The [payload](src/lib.rt) stops at the call to add an issue. It assumes ordinary decimal formatting. Drive discovery, errors, scheduling, log retention and server acceptance are separate. On Linux the root of an absolute path can be a different filesystem from the workspace mount, so this observation does not establish job storage capacity.
