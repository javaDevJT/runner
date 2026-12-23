# Worker mask setup

[Wire field names](../incoming/README.md) and the [enum declaration](../enum_values/README.md)
are linked to the worker's decisions. The job's `Mask` array carries
`Type` and `Value`. Before serialization, an empty list disappears.
Distinct compares the decoded type and case-sensitive text, coalescing
null to empty. The [history proof](src/lib.rt) tests membership against
any finite sequence of earlier normalized entries.

[The worker](sources.tsv) handles secret variables first. The two debug
names are exempt regardless of their values. Other eligible variables
are trimmed and added both whole and as trimmed nonempty CR/LF parts.
On the hint path, only Regex (2) compiles. Variable (1) and other decoded
values, including the default zero, produce a warning. Both registration
functions ignore null and empty text. For a nonempty regex the constructor
uses the exact pattern. Success is followed by registering that literal
text through the encoders. A failed compilation stops setup before
endpoint parameters, culture installation and normal job tracing.

Every nonempty authorization parameter is registered unchanged. This
includes whitespace. The separate workflow command rejects blank data
and masks its own echo. Its full original value and trimmed nonempty
parts both enter the registry. [Redaction](../redaction/README.md)
describes matching, merging and output.

These decisions apply to decoded non-null hint objects and use observed
trimming, compilation, variable and endpoint processing outcomes.
They do not assume that a host regex implementation accepts the same
language or uses the same character indexing as .NET. A compiler error
must not become an unmasked continuation. The model does not require
an implementation to emit pre-initialization input diagnostics.
