# A complete direct operation

Choose one [route](../routes/routes.tsv) and supply the inputs observed
at the caller. One value now determines the base, method, path template,
ordered query schema, [credential and authorization](../direct_auth/README.md),
request body, [formatter](../encoding/README.md), reply and explicit
Accept and retry headers. This prevents a change from combining the
destination of one operation with another's response or credential.

Acquire uses the reference URL and runner OAuth. Renew and Complete use
the job endpoint and job bearer. The signed Append route keeps a supplied
URL and adds a query contribution. Its second attempt adds no direct
retry header. A separate SDK retry handler can attach its own marker.

A plan describes what to send when an operation is selected. It assumes
the caller has selected an allowed destination, resolved any placeholders
and obtained the right token values. It does not perform network I/O,
encode JSON, create OAuth assertions or evaluate TLS or redirects. For
services discovered by resource ID use the [VSS plan](../vss_request/README.md).
