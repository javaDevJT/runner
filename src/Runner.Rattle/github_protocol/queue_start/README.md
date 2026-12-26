# Starting the worker queues

A [Run Service job](../publication/README.md) requests Results only.
A legacy job requests both client paths. Both enumerate the same
system service endpoint. The [client decision](src/lib.rt) takes the
number of matching rows and the presence of nonempty access-token and
receiver strings. It distinguishes invoking the Actions initializer
from successfully opening a [live socket](../feed_open/README.md).

The worker attempts initialization before checking for an existing
consumer group. A connection error can therefore stop even a repeat
call. A missing plan or timeline only stops a fresh launch. The host
observes resources, dictionaries and client initialization, including
receiver URI parsing. This model starts with a readable request and
does not assign a particular network outcome.

For a fresh instance, both flags start false. Successful initialization
sets the Results flag. An initialized client in hybrid mode sets the
telemetry flag. The startup block leaves existing true flags set.
The [delivery budget](../results_delivery/README.md) can subsequently
disable the client.

| Position | Consumer invocation | Stored join array |
| --- | --- | --- |
| 1 | Console | Console |
| 2 | Actions files | Actions files |
| 3 | Results files | Timelines |
| 4 | Timelines | Results files |

A fresh launch installs the initial timeline before invoking all four
consumers, including in Results-only mode. These orders describe calls
and array positions. The [shutdown join](../queue_shutdown/README.md)
waits on all four. Completion order and interleaving remain external.

The outer worker cleanup region begins after startup and the
performance marker. The fallback proof assumes the host has actually
reached the cleanup statement, with earlier finalization work complete.
A prior call that cleared the queue prevents another drain even if
that call had thrown. The last two results say whether the error
escapes and whether this call can retrieve queue telemetry. The
outer caller discards that return value.
