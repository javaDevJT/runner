# Docker port rows

The original worker reads each `docker port` output line with an anchored expression. It expects a decimal target, a slash, a word protocol, the exact separator ` -> `, a nonempty host, a colon and a decimal host port. It drops a nonmatch. For example, `08/tcp -> [::1]:0123` writes the string `0123` at key `08`.

The left side never includes the protocol in its key. On the right, a colon after a host character starts a new tentative suffix. A later colon clears that capture. This permits IPv6 and preserves the greedy host group. A trailing space or carriage return prevents a match. The .NET end anchor can match immediately before one final newline.

The [state machine](src/lib.rt) takes UTF-16 code units. It computes ASCII classifications directly and accepts the .NET decimal and word classifications for other units as observations. The matcher timeout, process output framing and the creation of the string context values are effects outside this proof. The service dictionary separately resolves repeated target ports.
