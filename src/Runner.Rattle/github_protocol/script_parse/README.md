# Splitting the shell command from its arguments

Both the display and execution paths split at the first literal
ASCII space. Quotes are ordinary bytes at this point. No whitespace
is removed from the command. A leading space produces an empty
command, and a tab by itself does not end the command.

The handler applies TrimStart to the remainder. The boolean supplied
for each byte is the runtime whitespace classification of its
character. After the first retained character the entire tail is
preserved, including trailing whitespace. Input is the selected shell
string, after template evaluation and default selection. The special
hook branch for exact system shell names bypasses this split.
