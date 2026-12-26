# Post-checkout state and credential removal

Checkout v1.1 writes Git configuration before fetching. It emits state
only after checkout and any requested submodule operations succeed.
If a later operation fails, the successful write alone supplies no
cleanup state. The two outputs of `publication` keep those facts separate.
A successful removal request also provides no evidence of server-side
revocation or guaranteed file changes.

The provider saves the path, a compact JSON array of modified keys and
the unquoted header value. The proof uses opaque values and the existing
plugin command encoder. The post action expects the exact `STATE_` names.
A missing path fails before loading Git. Empty JSON yields the default
null list. For each listed key a nonempty saved value permits an unset.
A failed unset warns and rewrites an existing config file, dropping all
lines containing that value under ordinal comparison.

The pre-fetch lookup passes an empty value to its removal helper. A failed
unset there only warns. The post action's value-aware removal is separate.
The boolean observations describe Git exits, JSON decoding, file presence
and containment tests. Process and filesystem exceptions can interrupt the
sequence. No cleanup state or credentials are read from a real repository.
