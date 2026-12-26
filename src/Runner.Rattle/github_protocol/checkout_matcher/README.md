# Git problem matchers

Both main tasks and the v1.1 cleanup task write a UTF-8 file without
a byte order mark under the runner temp directory. The GUID string is
an input. After adding the matcher by filename the plugin asks to remove
it by owner in a finally block, including when the provider throws.
The remove command does not promise deletion of the file.

The matcher patterns differ. Version 1.0 captures the text following
`fatal: ` in group one. Version 1.1 also accepts `error: ` and moves the
message to group two. Matching is case-sensitive. For a single stripped
line and a matcher that ran without a timeout, the worker skips a blank
capture and chooses error severity for a nonblank one.

The command receiver assumes successful line framing and decoding,
including any legacy percent escapes. The output decision assumes the
group is installed, is reached by the matcher's priority order and is
given the correct Unicode whitespace observation for the captured text.
