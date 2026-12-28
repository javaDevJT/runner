# Token validation under the provider lock

The supplied provider returns the sent token from its validating hook. A null or already authenticated token bypasses the protected block. Otherwise the provider first [reads the response identity](../token_subject/README.md), then optionally stores a new token, emits the validation event and marks the object authenticated. A malformed identifier interrupts the sequence before storage. Failure in the store or event prevents the later calls.

The finalizer still runs when one of those operations fails. It checks the token in the cache at that instant against the object sent with the request. A different object survives unchanged. If they match, the finalizer reads the candidate's authenticated flag and either installs it or clears the entry. The [invalidation rule](../oauth/README.md) also compares references. It clears before invoking the storage removal hook, which has no test for whether the token originally came from storage.

Token numbers represent reference identity. The model receives the observed flag at the finalizer, callback outcomes and the host's GUID parse observation. The contracts cover control flow around the callbacks and the flag update. They make no assumption about thread scheduling, persistent storage or confidentiality.
