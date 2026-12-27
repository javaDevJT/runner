# Monitor and helper text fields

The [job monitor](../handoff/README.md) is a host-local consumer. The [Linux monitor](../../src/job_monitor.rt) additionally needs a connected IPv4 loopback socket, canonical GUID layout, and two nonempty fields without space, ASCII control bytes or DEL. The proof takes the observed textual job ID, token, URL and process ID. It preserves the Start payload exactly. GUID formatting, URI conversion, socket setup, partial writes and timing remain host observations.

A local completion guard exists only after Start has been written successfully. It requests a two-second delay after a successful End write. The C# completion path checks monitor configuration separately, and disposal can emit an additional EOF message. The [nonce rule](src/lib.rt) takes the observed compact UUID and admits exactly 32 hexadecimal digits before lowercasing. Actual UUID generation, uniqueness and path selection remain outside that rule.

The [hashFiles reader](../../src/hash_files.rt) accepts exactly one complete marker with either an empty payload or 64 hexadecimal digits. The C# callback uses the last marker and defaults to an empty string on no marker. These contracts assume successfully extracted, nonoverlapping markers with no process error.

The [update check](../../src/self_update.rt) takes the lowercase computed digest and checks the separator after it. The upstream helper also emits lowercase but compares the supplied hash exactly and skips validation on an absent hash. The Linux activation path requires a 64-digit value and ignores ASCII hex case. Earlier missing-field rejection is separate. The [source ranges](sources.tsv) support the reference decisions. The digest calculation and integrity of the host utility are assumed.
