# Background step coordination

A [control record](../background_plan/README.md) contains external step IDs for reporting. Runtime targets compare exact original keys. A missing context name falls back to the display name. A present empty name survives. Each new task shares the job cancellation signal and takes a shallow copy of the GitHub context when available.

| Control | Targets | Effect after a successful helper return |
| --- | --- | --- |
| Wait | Requested names, including previously waited names | Mark the names completed and flush known steps in the supplied order |
| Wait-all | Registered names outside the completed set | Mark and flush this remaining set |
| Cancel | Mark every requested name. Signal only known tasks still running | Mark all requested names completed and flush every known target. Discard the aggregate and report success |

These effects follow the optional grace wait. A previously finished task still contributes deferred data. An absent name still enters the completed set. Wait-all omits completed names, including names processed by a cancel.

The wait helper catches interruption only with a canceled caller token. It signals both cancellation sources on live tasks and gives the aggregate wait 7.5 seconds. A timeout at this second wait stamps a canceled result only on an unfinished task without a result. Other exceptions propagate. Cancellation before acquiring a [slot](../process_policy/README.md) precedes the protected action body.

Within the body, a linked cancellation takes precedence over a timeout. The timeout path records a failure and an issue. The worker releases its slot, merges any command result, applies continue-on-error and completes the step. Waiting flushes deferred outputs, environment and paths, then outcome and conclusion, before aggregating the result.

The [final sweep](sources.tsv) before post actions waits for any remaining tasks, then merges over **all** registered entries. It skips missing results and explicitly requested cancellations that actually ended canceled. A failed task still fails this sweep even if the workflow requested cancellation. `controls` takes the earlier job result immediately before this sweep, after ordinary step processing. The model takes the observed task states, issued tokens, completion order and caller-provided row lists as inputs.
