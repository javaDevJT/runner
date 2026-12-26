# Artifact declaration scanner

The input is one line after `File.ReadAllLines` and .NET trimming. A leading `#` suppresses the whole line, including any equals sign. There is no inline comment syntax. An equals sign anywhere in a non-comment line rejects the declaration before scheme or digest routing.

The delimiter fold retains everything before the **last** `@` in a nonempty reference and everything after the **first** colon in its digest. A second colon in the digest remains part of the hex candidate, where validation can reject it. A separate check covers the ASCII scheme grammar before `://`. An underscore makes a scheme invalid and allows the bare-reference path to run.

The byte representation preserves non-ASCII names. Delimiter bytes are ASCII. The reader supplies decoded text and physical line boundaries.
