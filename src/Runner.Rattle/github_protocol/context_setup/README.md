# Context values read at setup

The [worker](sources.tsv) requests a line for the secret source and
then one for the cache mode when those values are nonempty. The
repository check that follows rejects null before requesting a debug
line. A later directory-manager check rejects the empty string too.
The [proofs](proofs/Lib.antt) assume the repository value stays fixed
between these two reads and the second check is reached.

The debugger's job source uses `job` for absent, empty or whitespace
IDs. This differs from the [thread label](../dap_names/README.md).
Whitespace classification, the context lookup, log masking and any
filesystem restrictions are outside these observations. A request to
write a debug line does not imply that debug logging is enabled.
