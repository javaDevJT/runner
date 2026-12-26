# VSS update-state request

The legacy updater uses the configured pool and agent through the generic
client. Its caller supplies no cancellation argument to RunnerServer.
The generated VSS client uses PUT with the two query fields in order.
The empty trace is a supplied value. A broker update has no such request.

The query composes the notice and LF-joined entries with the same query
codec and VSS argument table as other requests. Drained text can include
a download URL and exception details. These are synthetic inputs to the
reference model. The presence of a field in this reference never authorizes
publishing a native runner credential or other private data.
