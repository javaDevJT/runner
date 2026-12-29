# Quoted debugger arguments

The command parser consumes UTF-16 code units after its caller trims the argument. Only a double quote opens the literal. A backslash removes itself and preserves the next code unit. For example, a backslash followed by the letter n yields that letter. The parser never interprets it as a newline.

The loop invariant relates the remaining input to the original parse. The result preserves the decoded sequence or an error category. Whitespace after the closing quote uses the same [character table](../lex_characters/README.md) as the expression scanner. No user text is needed for the examples. Constructing diagnostic text and executing a command are outside this contract.
