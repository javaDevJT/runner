# Quoted expression literals

The input starts after the opening apostrophe. Each character is
represented by its UTF-16 units. The scanner keeps a single quote pending until it can
distinguish a doubled quote from a closer. A pending quote at end of
input closes the string. A doubled quote instead contributes
one apostrophe and still needs a closer.

A backslash is ordinary content. Escapes such as a backslash followed by
`n` retain both units. The proof also covers newlines and surrogate pairs.
Only the decoded token and the distinction between a valid empty string
and a missing closer are returned. The next token is not evaluated.
