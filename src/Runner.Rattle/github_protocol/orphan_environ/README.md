# Linux tracking marker in procfs

The reference worker reads the environment file as decoded text. This
model receives the resulting text as UTF-8 bytes. NUL closes a field.
The original dictionary splits each field once at the first equals sign,
uses exact key spelling and overwrites a repeated key. Matching the exact
key followed by `=` gives the same projection without constructing a
dictionary containing every other variable.

The proof covers arbitrary input lengths, extra equals signs, consecutive
delimiters, the final unterminated field and the distinction between an
empty value and an absent key. The worker compares the selected value
ignoring case in a later operation. Real process environments, decoding,
permissions and races with process exit are external observations.

The reference implementation can write environment values to verbose
diagnostics. The models use synthetic values and do not expose a process
inspection or logging interface.
