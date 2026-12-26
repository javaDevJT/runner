# The reserved agent on the first lease

The [dispatcher's two renewal overloads](sources.tsv) share a completion signal. A return first has to pass the expiry read. Only then does a first renewal try to set the signal to zero. The pool overload then reads the name, once per dispatch. Run Service never reads this field. The model assumes one renewal loop per signal. A signaled worker can start before the name update is saved.

A missing reserved agent and a missing name both supply `None`. Empty names and ordinally equal names keep the current setting. Changing only case counts as a rename. Whitespace is a value. The comparison covers well-formed strings, with no trim or case folding.

The updated name is visible in memory before the ordinary settings save. An existing file is removed first. A write or attribute failure is caught without rolling back the name. The returned stage describes calls that failed. It does not guarantee the previous file still exists or that partially written data survived. Migrated settings use a separate save routine.

The dispatcher interpolates the expiry into a string passed to the trace method. The argument is evaluated even if the configured trace level discards the message. The pool request needs both an object and a value for its nullable `LockedUntil`. The Run Service reply needs an object. Its expiry is a non-nullable `DateTime`. Here `readable` refers to that member access after deserialization.

A bad return before the first grant never releases the signal. It consumes the same retry budget as an ordinary error. A later bad return overwrites the local request before the read fails, so the [lease model](../leases/README.md) sees `NoLockTime`. An exception thrown before assignment leaves the previous pool request intact. The [name policy](../renewal_policy/README.md) is reached only on a readable first pool grant.
