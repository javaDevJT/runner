# Listener lifetime and process outcomes

The decisions in [the model](src/lib.rt) bookend [assignment](../assignment/README.md).
Every exit code matters to a controller that might start another listener.
The inputs include results of attempted operations. No code in this package
accepts credentials, writes JIT files or connects to a service.

1. If present, import the JIT configuration before loading settings. Linux
   decodes a base64 UTF-8 dictionary, decodes each value as bytes, writes
   the named configuration files and refreshes user agents and VSS settings.
   An exception stops startup. The model describes a completed import.
   It does not guarantee rollback of preceding writes or validate filenames
   (Runner.Listener/Runner.cs:234-270).
2. Validate the work directory. If a readable migrated configuration exists,
   try it first. Use the original settings after a failed attempt, except on
   a hosted broker. A hosted broker propagates an exception and distinguishes
   a conflict from an ordinary failure. Adopt a successful migrated session
   without consulting the original path (Runner.Listener/Runner.cs:414-506).
3. Check shutdown before starting a poll. A refresh of `runner` configuration
   schedules a restart once the dispatcher is idle. A successful update that
   wins its race cancels and drains the read. Otherwise an accepted one-shot
   job can win the second race and cancel that read. The inputs identify
   which tasks won each race (Runner.Listener/Runner.cs:533-624,814-835).
4. During normal loop teardown, join the dispatcher before disposing of the
   session. A one-shot run suppresses deletion failures. A persistent run
   propagates the failure before reaching cleanup. The modeled cleanup result
   presumes the dispatcher joined and no other exception interrupted the
   finally block (Runner.Listener/Runner.cs:870-905).

## Outcomes at the boundary

| Code | Meaning |
| --- | --- |
| 0 | Normal stop or ordinary one-shot completion. The session loop also handles expired access and hosted deprovisioning this way. |
| 1 | Terminal error, including an unexpected failure awaiting the requested job result |
| 2 | Retryable failure at the outer exception boundary |
| 3, 4 | Update ready on a persistent or one-shot run respectively |
| 5 | Session creation conflict after applicable fallback |
| 6 | **Internal only.** Reload settings and repeat the session using the same run mode. |
| 7 | Version denial with error code 1 and `ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE` enabled. The ordinary exit is 1. |
| 100–105 | Hosted job result in enum order, from succeeded to abandoned |

`ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED` both requests the numeric
result and selects a one-shot run. The other two triggers are `--once` and
the stored ephemeral setting. Neither requests the numeric result by itself.
`RunOnceAsync` initializes its local result to success and publishes it in a
finally block. An exception before assignment differs from a fault while
awaiting the completion task (JobDispatcher.cs:343-355).
[The return clauses](src/lib.rt) link the six task results to numeric JSON
and the worker exit decoder. The `numeric` clause requires a numeric
encoding for every task result. Given its JSON number, the returned exit
code must equal that number plus 100. This catches a wrong exit code even
when the enum and JSON tables still agree.

The outer exception behavior comes from Runner.Listener/Program.cs:129-169.
The listener handles runner removal inside the message loop separately
from an uncaught runner-not-found exception. The [source map](sources.tsv)
also distinguishes the internal restart from an externally visible exit.
