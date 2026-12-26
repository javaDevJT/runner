# Input environment variables

The Linux handler starts with a case-sensitive environment and applies `STATE_` values using their original keys. Null state values become empty strings. Node and container handlers then export their merged inputs. Composite actions read an inputs dictionary, and runner plugins receive a separate inputs argument.

For ASCII keys, replace spaces with underscores, convert letters to uppercase and add `INPUT_`. Punctuation such as periods and hyphens survives. The [proofs](proofs/Lib.antt) check that `foo bar` and `foo_bar` both become `INPUT_FOO_BAR`. If the first is supplied and the second is a missing declaration with a default, the default wins that variable because it is added later.

[Input resolution](../action_inputs/README.md) runs even for handlers that skip automatic environment export. The assignment proof accepts a mapping from exact spelling IDs to exported environment IDs. A missing mapping gives no result. The caller must provide the actual invariant-case spelling for non-ASCII names. The proof covers the assignment sequence before later context, runtime, Docker or process-specific environment handling.
