# Broker and Run Service send helpers

The [HTTP result reader](../raw_reader/README.md) starts after the raw
client and credential handler have produced a response. These contracts
check the overloads leading to that point. The result path exposes
two separate decisions, whether to read a successful response as a
typed value and whether to read a failure as text.

| Operation | Read on success | Read on HTTP error |
| --- | --- | --- |
| Open session, delete session | Yes | No |
| Poll, acknowledge, acquire, renew | Yes | Yes |
| Complete | No | Yes |

Discarding a returned object does not skip the typed reader.
The success factory for a typed result stores 200 even on a 204.
Completion preserves the HTTP status. So does every returned failure.

A body read can itself fail. Both result paths keep the status and put
the read exception message after a fixed prefix. A suppressed read
leaves the body absent. These strings describe internal SDK fields.
They do not authorize forwarding server text or exception details to
logs, telemetry or issues.
