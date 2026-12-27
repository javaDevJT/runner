# Debugger setup, cancellation and failure reports

[Setup](sources.tsv) waits for the relay connection, then for the
debugger client to finish configuration. Each timeout uses an
independently parsed positive Int32. No application clamp guarantees
that a host timer can represent it.

| Variable | Default | Unit |
| --- | --- | --- |
| `ACTIONS_RUNNER_DAP_TUNNEL_CONNECT_TIMEOUT_SECONDS` | 30 | seconds |
| `ACTIONS_RUNNER_DAP_CONNECTION_TIMEOUT` | 15 | minutes |

A connect cancellation while the job is canceled propagates directly.
Otherwise a connect timeout and any other exception from ConnectAsync
become debugger tunnel failures. During the readiness wait a local
timeout becomes TimeoutException. The job's cancellation filter still
wins over that timeout. A propagated cancellation is tested again at
the setup catch, allowing the job token to change between observations. A tunnel drop delivered through the readiness
task is already a typed relay failure. The ordinary observation
`Exception` in the readiness branch excludes that typed failure.

The [setup path](../publication/README.md) determines whether the setup
child fails, cancels or completes. The two extra results indicate a
tunnel infrastructure error and a best-effort StopAsync call. Failed
setup stops a debugger only after acquiring it. Connection telemetry
uses the [existing formatter](../telemetry_inputs/README.md). The generic
case names an exception type and sends no exception message.

An enabled debugger with invalid configuration goes to ordinary setup
failure before ConnectAsync. An intentionally disabled debugger has
no connection attempt or connection telemetry.
