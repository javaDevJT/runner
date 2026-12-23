# Secret variables before log formatting

[Worker initialization](../mask_setup/README.md) checks the secret flag and excludes both debug keys, regardless of value. Every other nonempty trimmed secret supplies one **whole** value, followed by its nonempty trimmed CR/LF fields. The whole value preserves internal whitespace and delimiters. Its encoding can cross a line boundary, so encoding each field alone leaves a gap.

The two [production rules](../production.tsv) narrow the exemption to raw Boolean spellings and also retain the untrimmed whole when trimming shortens a nonempty secret. The proof pairs both decisions for any flags and lengths. Every upstream registration survives, and only an exempt key with a non-Boolean value can go from ignored to registered. Name and Boolean matching use ASCII case folding on the two known names and literal spellings. Malformed or padded values on a debug key have their own regression cases.

The sequence proof takes the observed trimmed value and the individually trimmed fields. It tracks the exact ordered candidates submitted for each [encoder](../mask_encoders/README.md), including UTF-8 shifts for Base64. The store ignores empty results and deduplicates original and derived values. The model relies on the host for trimming, field splitting, transformations such as Base64 and insertion into the set. The variable reader, hint processing and endpoint parameters have separate contracts.

See the [upstream ranges](sources.tsv).
