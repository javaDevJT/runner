# Native interrupted-log pass

The [Linux listener](../../src/log_recovery.rt) reads a bounded spool
from one job. Only complete frames count toward the line limit. Even a
well-formed frame for an undeclared step consumes a position. A partial
tail after the limit never reaches decoding. The `well_formed` observation
covers UTF-8, the separating space and a valid GUID. A rejected frame
prevents the GET. These are local constraints on the reference
dispatcher's directory scan and upload path.

After [matching the first record](../recovery_record/README.md), a
previously absent reference requires a create and append. Existing
references require an append only. The `routes` contract describes
which locations must be available to finish those requests. It makes
no assumption about what an individual server advertises.

The `checked` transition adds the [native discovery check](../../src/legacy_registration.rt).
When the timeline and log routes are already available, an existing
reference needs no other route. Before creating a new reference, the
client must also know the records route. An absent route can trigger
one OPTIONS call if the client has yet to make it. A failed lookup
prevents creation and append. This proves a request decision. The
validity of the discovered endpoint remains an input.

Start `step` with `Some(false)`. A successful creation and append make
the state `Some(true)`. Unmatched records preserve the state. A bad
existing reference, failed creation or failed append makes it `None`.
That state suppresses every subsequent send, including the closing
PATCH for an earlier successful record. Bytes accepted before the
error are still on the server. A skipped record and an aborted pass
therefore have different consequences.

The inputs to these decisions include the results of grouping, lookup
and I/O in [the native client](../../src/legacy_job.rt). The proof does
not authenticate a frame, prove the grouping code, or establish that
a requested PATCH succeeds.
