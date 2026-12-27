# Generated script bytes on Linux

A generated script uses UTF-8 without a byte-order mark. On Linux
the handler preserves the supplied line endings. For exactly `cmd`
it adds an echo directive. Exactly `powershell` and `pwsh` add an
error preference, the original contents and an exit-code check,
separated with LF. The check has no final newline.

The source uses a case-sensitive switch here even though the format
and extension dictionaries accept other casing. A pre-existing hook
file gets no replacement contents. The input is the decoded string,
so malformed UTF-16 and file write errors remain outside this decision.
