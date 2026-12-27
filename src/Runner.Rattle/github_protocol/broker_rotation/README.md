# Broker credential changes between polls

Each listener registers once after creating a session. The
[teardown decision](../session_request/README.md) can detach its
handler without clearing the initialization flag. The model treats
a fresh listener object as a fresh pair of false flags. Enabling or
deferring authentication migration raises the same event. Changes
coalesce into a single pending bit.

The broker listener reloads credentials and connects before its
next receive when that bit is set. A legacy listener consumes the
bit only after receiving a migration message. It first loads the
credential and checks whether the base URI changed or a connection
is missing. It may connect once in that check and again when forcing
the pending refresh. A successful forced refresh clears the flag,
including the case in which the force method has no URI and returns
without connecting. An exception before that assignment preserves it.

A [forced token message](../listener_refresh/README.md) or poll-error
refresh does not itself clear a pending change. The contracts use
sequential observations and do not model an event racing an await.

The upstream broker sets the new URI before constructing a connection
and marks the channel available only after acquiring the HTTP client.
It does not first clear an existing availability flag. If reconfiguration
fails, a subsequent update can see a matching URI and an old true flag.
The replacement tuple records these field writes, including this
partial update. It makes no recommendation to reuse the old channel.
