# Step names and publication times

The root dictionary uses the empty scope name. Reading a missing scope or step initializes it. An existing value must be a dictionary. The explicit clear method replaces a present entry, leaving an absent entry alone. This method is modeled separately from the actual calls to read scopes.

An ordinary step publishes an output immediately and gets a [reference](../step_references/README.md). A missing context name or a name starting with two underscores suppresses the write. Validation of the output key comes first. A legacy command always rejects an empty key. A file assignment such as `=value` passes the simple pair reader because it tests the whole line. The immediate setter rejects the empty key. The deferred buffer can accept it. The heredoc parser checks both the name and delimiter before this model starts.

The file and legacy command handlers can buffer writes before the context-name check. Flushing buffered entries calls the underlying step dictionary directly and discards the reference. See [output write order](../step_dictionary/README.md). Statuses always exclude generated names. They update at ordinary completion or on deferred flush. The caller decides whether control reaches a flush, including when an earlier environment write fails.

`qualified` preserves a missing top-level name. A nonempty parent adds a dot even when the child name is missing. Qualified strings can therefore differ from the raw keys used by the step dictionary.
