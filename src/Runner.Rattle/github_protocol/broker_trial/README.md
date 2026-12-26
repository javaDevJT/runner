# Initial broker session with migrated settings

A listener using `.runner_migrated` and the optional OAuth authentication
migration are separate choices. [Credential selection](../settings/README.md)
can prefer a migrated OAuth file, while the startup switch still depends
on the original scheme and presence of the default key. The [examples](proofs/Lib.antt)
show all three combinations where either choice succeeds.

The [decision](src/lib.rt) receives the classified exception and the
counters **before** this observation. The [upstream classifier](../sessions/README.md)
uses the following precedence.

1. Rethrow requested cancellation or a revoked access token, leaving the
   trackers untouched.
2. For a non-conflict, count one migrated failure. The third ends the
   trial before the ordinary classifier can run.
3. When authentication migration is allowed, defer it for 60 minutes and
   retry after 30 seconds. This also bypasses the conflict and clock
   trackers. The host supplies the observed permission on each attempt.
4. Otherwise a conflict increments its own count. The eighth returns
   conflict. Invalid client, missing agent or pool, access denial,
   unauthorized and invalid operation fail immediately. An OAuth clock
   skew error uses the ordinary 60-attempt tracker if reached. The
   migrated-failure limit ordinarily ends this trial much sooner.

The production [selectors](../../identity_rules/src/lib.rt) consume
post-failure counts and prioritize migration over invalid clients,
access denial, unauthorized errors and conflicts. These are resolved
exception classes. The selectors do not infer a type from an HTTP status.
Other typed errors continue through the full classifier.
The theorem for `decision` compares this composition with the complete
C# rule for all byte counters.
Saturation at 255 leaves all relevant thresholds unchanged. This
establishes the context in which the budget is meaningful. It does not
establish that a caller always derives the right exception or consults
the ordinary classifier.

The controller adopts a successful trial. After failure or an exception,
a hosted broker cannot use the original settings. A non-hosted broker
can. `fallback` reports both the upstream controller path and the local
permission to initiate a new connection. While stopping, the local
selector refuses new work even if an exception would cause C# to enter
the original path with a canceled token. No established session is
replayed.
