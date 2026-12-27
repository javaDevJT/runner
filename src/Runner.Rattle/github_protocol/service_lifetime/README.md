# Service lifetime and release

The host maintains separate maps for types and instances, keyed by
the requested interface. [Type lookup](sources.tsv) inspects the
non-inherited service locator and its exact `Default` property.
The source guard checks the default implementation name, including
the singular `ResultServer` used by `IResultsServer`.

On a cache miss the host computes a candidate before trying to add it.
Another thread may publish first. The [proof](proofs/Lib.antt) returns
the winner in that case, but a failed local construction still throws
before insertion. A direct `CreateService` uses the type map and always
constructs and initializes a new instance. A `GetService` cache hit
does neither.

For both kinds of job acquisition and the worker's diagnostic broker
probe, the caller explicitly creates a separate instance. The job
dispatcher, including failure reporting, and the worker use the cached
Run Service wrapper in their respective hosts. They await connection
before proceeding. A [retained client](../server_activation/README.md)
inside a partially updated wrapper does not make a failed await succeed.

Inputs are opaque identities, an optional candidate, and the winning
entry observed on a lost insertion race. The model assumes a valid
service locator with at most one matching named argument, a correctly
typed initialized instance on success, and no cache removal. It covers
one host and one requested interface at a time. It does not assign
identities across processes or guarantee transport isolation.
