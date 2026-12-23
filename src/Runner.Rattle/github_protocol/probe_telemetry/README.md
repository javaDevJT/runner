# Connectivity telemetry and field presence

The [task inputs](../worker_probes/README.md) and [broker loop](../broker_probe/README.md) feed the worker's telemetry list. A group of ordinary or DNS tasks must finish its combined wait before any response is appended. A failed wait contributes a single failure message. A later conversion error can leave earlier messages in the list. The independent groups can still run after an error.

The recurring service task accumulates exact endpoint text. Each returned result uses its start time, status, optional request ID and elapsed milliseconds. An exception uses its catch time and message and leaves the failure bit unchanged. The SDK compares the actual status with `OK` and `canceled`. It sets the bit even for the HTTP result `http_OK`. A service input parse error is General. Check and collection failures are ConnectivityCheck.

A broker connection exception handled within the probe becomes a disconnected result with one error. A null result contributes nothing. A failure caught outside the probe uses the separate task failure format. The [typed field catalog](../queue_fields/README.md) keeps a false flag and an empty collection for both DTOs and omits zero broker counters. A non-null empty close reason still has a key.

Time formatting, compact JSON, exception details and task outcomes are observations. The outer [job telemetry](../job_telemetry/README.md) proof applies masking and selects the completion format.
