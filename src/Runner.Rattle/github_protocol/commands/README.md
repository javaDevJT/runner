# From process output to the command handler

[Source anchors](sources.tsv) cover all fifteen extensions, the built-in
stop command and the two grammars. The modern parser trims leading
whitespace and needs an opening and closing `::`. Failing that, the
legacy parser looks for `##[` anywhere in the original line and reads
through the first closing bracket. Each candidate must already be in the
case-insensitive registry. Only the plugin scope registers the internal
path command. A stop token is registered separately.

The parser inputs are the observed delimiter and membership tests.
`extension` lowercases ASCII names before lookup. `dispatch` separately
receives the original spelling. The disabled notice comparison in this
revision uses case-sensitive equality, so `NOTICE` and `notice` differ there.
While paused only a matching nonempty token resumes. The pause decision
uses registration, equality with the reserved name `pause-logging`,
UTF-16 length and parsed flags. An override can let an invalid token
through. Telemetry still records the invalid input.

Modern [property lists](../command_entries/README.md) split on commas
after trimming the entire suffix. Legacy lists use semicolons and keep
the suffix unchanged. Only [pairs with two nonempty entries](../command_properties/README.md)
contribute. Later writes to a case-insensitive property replace earlier
ones. `escape` checks the production byte decoder on every triple.
The C# tables replace percent last. The scanner consumes successful
triples once, so a decoded percent does not restart decoding. These
contracts cover the mapping. The byte scanner still needs to consume
exactly one complete successful triple or preserve the next character.

`echo` concerns the extension dispatch path. The manager echoes pause
and resume separately. The add-mask extension warns on whitespace-only
data and echoes a fixed masked marker for valid input when enabled.
Extension exceptions report only the command name for extensions that
omit echo, record the error and set the command result to failure.
`permitted` models the special opt-in check for set-env and add-path
after each source has been parsed. `deprecated` takes the previous
telemetry bit for the specific save-state or set-output command.
The first use of each records telemetry even if the server has disabled
deprecation warnings. This happens before the command checks for a
required name. With warnings enabled, subsequent uses still warn.
