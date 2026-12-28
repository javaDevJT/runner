# Once per SDK handler

The first completed HTTPS setup consumes the callback check even
when there is no compatible handler or no callback. VSS performs a
separate client-certificate check on that same send. A plain HTTP
request leaves both checks pending. The reference returns an event
for every observation, including sends that leave everything alone.

The induction proves that every later event after a completed HTTPS
check is empty, for any remaining sequence of schemes, transports
and available settings. This result is per handler and assumes
serialized sends with no exception while applying settings. It makes
no assumption about parallel entry or a different handler instance.

The model records the decision to copy an existing configuration.
It neither executes callbacks nor models certificate validation or
the behavior of a network stack.
