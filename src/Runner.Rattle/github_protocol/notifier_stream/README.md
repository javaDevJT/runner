# Partial writes on the local notification stream

The sender sees the full [framed size](../notifier_record/README.md),
including the length bytes. The current suffix shrinks after a successful
partial write. Zero is a connection reset. An exception abandons this
item. The next record starts independently.

The [proof](proofs/Lib.antt) composes arbitrary finite prefixes of send
observations. Extra observations after any terminal state leave the
result unchanged. An incomplete prefix returns the remaining count.
Socket scheduling, channel admission and remote delivery remain external.
The model only uses lengths and send outcomes.
