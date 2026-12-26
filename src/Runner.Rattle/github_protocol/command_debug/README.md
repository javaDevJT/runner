# Debug and group writes

The [command manager](../commands/README.md) suppresses the raw debug
input even with command echo enabled. Separately, a debug extension
forwards the decoded payload to the global debug writer.

The writer first replaces CRLF with LF. It splits on LF, keeping every
segment. These contracts carry one pending CR so a bare CR survives
and only the last CR in a run before LF disappears. A trailing LF yields
an additional empty segment. An empty message produces one tagged write
and a null message produces none. Every segment gets `##[debug]` before
the execution context masks it.

The grouping extensions each use one output call. The opening marker
includes the supplied text even when it spans lines. The closing marker
discards that text. Actual log splitting and console delivery happen
after these raw write decisions.
