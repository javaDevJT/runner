# Which process contract applies

The invoker has several overloads. Its common wrapper passes the caller's flags through to the SDK and supplies defaults for omitted arguments. The following table describes the Linux calls. All the listed invoker paths close the input pipe after a first successful write when a channel exists.

| Caller | Require zero | Kill immediately on invoked cancellation | Standard input | Priority |
| --- | --- | --- | --- | --- |
| Listener starting a worker | No | Yes | Closed | High |
| Script on the host | No | No | Optional line | Ordinary |
| Node action | No | No | Closed | Ordinary |
| Script with Docker exec | No | No | Closed | Ordinary |
| Debug REPL | No | Yes | Closed | Ordinary |
| Plugin host | Yes | No | Serialized context | Ordinary |
| Docker status overload | No | No | Closed | Ordinary |
| Docker list overload | Yes | No callback | Closed | Ordinary |
| Docker login | No | No | Password line | Ordinary |

A hook replaces a step host's invoker call. Its script runs separately on the default host with a serialized request. Non-step callers ignore the host selector. The debug REPL uses the local host for infrastructure steps. For action steps with a job container it prefers an enabled hook over a nonempty Docker ID.

The [startup](../process_start/README.md), [stdin](../process_input/README.md) and [signal](../process_signals/README.md) decisions share the same flag selection. The signal trace starts at an actual callback. The Docker list overload passes an uncancelable token. For integer Docker results the caller determines whether the token can fire. This trace includes the direct process targeted by the SDK. Linux process group ownership and PID reuse protections are separate runtime concerns.
