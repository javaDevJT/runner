# Issue data and Results annotations

[Command validation](sources.tsv) works on the original strings and
the signed 32-bit results of TryParse. A missing or unparsed start
is replaced if its end parses. That substitution updates the text and
flags. The numeric out-parameter used by the subsequent reversed-range
check is still zero. An unpaired negative end thus removes both fields.
Unparsed properties survive unless the handler explicitly deletes them.
The column check uses raw line spellings, so `01` and `1` describe
different lines here. The enhanced-annotation switch controls a
debug message. Only the reserved telemetry key is filtered.

The [Linux path rules](src/lib.rt) use a case-sensitive prefix with
a directory boundary. Equal paths produce an empty relative string.
That still allows recording the repository while retaining the file.
A container translator supplies the host path. The prefix length here
is in UTF-8 bytes. For valid text, consuming an equal prefix through
an ASCII slash cuts at the same character as the ordinal comparison.
The caller supplies nonempty paths, the workspace, and original
property values.

[Results extraction](../completion/README.md) can also receive issues
outside the command handler. For command issues, `coordinates` applies
the validation decisions before selecting a log-line fallback. The
proofs call the six production [annotation policies](../../record_rules/src/lib.rt)
for line and column edits, numeric values, log fallback, messages and
paths. Their expected results come from the [C# rules](specs/Lib.antt).
The caller supplies the observed parse and whitespace checks. The
effective message is the masked and bounded issue text if nonblank,
with a second chance from the data dictionary. A whitespace-only file
can qualify for category Code yet yield an absent annotation path.
The title is retained verbatim. The step and infrastructure defaults
are zero and false. The model covers the resulting values, leaving
character classification, container translation and actual JSON
serialization to the host.
