# Built-in plugin output

The SDK writes legacy commands under a stdout lock. The functions return bytes before the Console.WriteLine delimiter, with one invocation per debug line. Each non-null source string is represented by its well-formed UTF-8 bytes. At the pin Escape replaces semicolon, CR, LF and closing bracket. Each replacement contains none of those input characters, so a byte pass can model the four string replacements. The theorem preserves the remaining bytes exactly.

Percent itself is retained. The same emitted text `%0A` can originate as a line feed or the three literal characters. The [legacy decoder](../commands/README.md) recognizes the uppercase triple in either case. This is a loss of information, even for an otherwise valid message. The received function identifies one possible legacy replacement. It does not add recursion or assume that a parser accepted a command.

For save-state both fields are escaped. For the internal checkout command neither the repository name nor the path uses Escape. The Boolean uses the .NET spellings True and False. An arbitrary string in that command can therefore include delimiters. The [internal workspace receiver](../workspace_command/README.md) has separate validation. This module describes the producer, without treating the output as safe for an arbitrary caller or granting any publishing privilege.
