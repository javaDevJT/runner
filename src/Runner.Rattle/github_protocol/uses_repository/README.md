# External repository references in composite actions

This is the external repository branch of the pinned pipeline converter. It runs after registry, workspace and self-repository handling. The converter requires exactly one `@`, a nonempty ref and at least two nonempty repository components. Both slash and backslash divide components before the ref. Empty components disappear. The first two surviving pieces form the repository name, and any later pieces form the directory. Both outputs use forward slashes. Characters within the ref survive, including separators and spaces.

The byte fold treats only the three ASCII delimiters specially. `chunks` proves that a boundary between reads cannot change its result. `None` denotes a validation error, including the external case where the converter records an error and returns an incomplete step. The observed bytes are the decoded string in UTF-8. Lexical validity alone grants no filesystem access or authorization to download an action.
