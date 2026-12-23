# From a listener message to authenticated work

[The listener](../handshake/README.md) supplies a decoded outer tag. The
inline path carries a job directly. A reference can request acknowledgement.
An update or a previously accepted one-shot job retains either kind. Only an
acknowledgement that reports a missing reference to an ephemeral runner ends
the loop successfully (Runner.Listener/Runner.cs:679-728). Other acknowledgement errors allow
acquisition. Acknowledgement here means the call in the listener interface.
Its actual wire behavior depends on the listener implementation.

| Reference | Address | Identity | Arguments |
| --- | --- | --- | --- |
| Empty RunServiceUrl | Configured server, discovered ActionsRunServer route | Primary runner credential | GET with runner request ID |
| Nonempty RunServiceUrl | Supplied Run Service base | Runner credential with migration allowed | POST with runner request ID and optional billing owner |

A missing base blocks a reference. The [request policy](../flow/README.md)
preserves the selected pair. Only successful Run Service acquisition resets
throttling. The reset occurs before the dispatcher reads the job. Even a
null response can therefore reset the counter. Only typed missing, taken
and unprocessable errors increment it. Other raw failures allow another
poll and can defer migration for one hour. Legacy errors propagate to
the surrounding listener (Runner.Listener/Runner.cs:730-787).

`authorized_work` composes receipt, request selection, delivery, first lease
and endpoint selection. Its postconditions forbid work while updating,
after a prior one-shot receipt, without a decoded inner job, after the
renewal task ends, on cancellation, without a grant, or without a unique
[system connection](../bindings/README.md) with usable OAuth credentials.
For a finite prefix with no decisive renewal event, permission remains
false. The inner message type independently selects the lease mode
(JobDispatcher.cs:93,384-436,734-745,1244-1249). Legacy renewal can run
before the worker validates the endpoint. Both modes must reach that
validation before authenticated work (JobRunner.cs:64-97).

The model takes already decoded fields, the outcome of credential
selection, HTTP outcomes, cancellation and renewal task state as observations.
`modern` classifies the inner tag. `Observation.run_job` supplies its result.
The process scheduler, URI parser and asynchronous delivery order remain
outside the proof. A positive result authorizes the modeled step. A later
setup or transport failure can still prevent work.

Message deletion follows the listener's finally block. Queue listeners
delete an eligible message with a valid session. Broker deletion is a no-op.
A cancellation that missed its job is retained only while blocked. Hosted
shutdown skips both deletes. A missing runner skips session deletion and
forces local cleanup. Otherwise completed ephemeral work determines local
cleanup. The cleanup result assumes the dispatcher joined and deletion
returned or its exception was suppressed for a one-shot run
(Runner.Listener/Runner.cs:790-807,841-866,870-905).
