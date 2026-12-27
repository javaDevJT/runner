# Resolving a configuration prompt

For an unattended run the listener returns the default if nonempty. If the option is optional it can otherwise return empty text. A missing required input terminates configuration. No terminal is consulted.

An interactive reply is trimmed before applying this decision. A blank reply can take a default without validation. A nonempty invalid reply always prompts again. The finite trace can end while waiting for another answer, which differs from rejecting an unattended configuration.

For the replace prompt the default is no. A present flag avoids the prompt entirely. The four comparison observations correspond to `true`, `false`, `Y` and `N`. The first two use ordinal case-insensitive comparison, the letters use current culture. The framework performs those comparisons and chooses ordinary or secret input. The proof checks what follows each outcome.
