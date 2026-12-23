# The reserved agent on the first lease

The [dispatcher's two renewal overloads](sources.tsv) share a completion signal. After a normal return the first renewal tries to set it to zero. The pool overload then reads the name, once per dispatch. Run Service never reads this field. The model assumes one renewal loop per signal. A signaled worker can start before the name update is saved.

A missing reserved agent and a missing name both supply `None`. Empty names and ordinally equal names keep the current setting. Changing only case counts as a rename. Whitespace is a value. The comparison covers well-formed strings, with no trim or case folding.

The updated name is visible in memory before the ordinary settings save. An existing file is removed first. A write or attribute failure is caught without rolling back the name. The returned stage describes calls that failed. It does not guarantee the previous file still exists or that partially written data survived. Migrated settings use a separate save routine.

A null request after the first pool call is different from an absent name. The signal is already set, and error recovery tries to read the missing request's lock time. The [lease model](../leases/README.md) records this as `NoLockTime`. This is conditional on a null return reaching the dispatcher, separate from transport errors, decoding failures and the [start race](../dispatch_start/README.md). The [Linux renewal policy](../renewal_policy/README.md) links the caller's first-renewal flag and optional proposal to this name decision.
