# Finding the first expression closer

Both template readers begin at the end of the opening sequence. The
caller supplies the result of the SDK's opener search. A quote toggles
string mode. Two adjacent quotes therefore restore the prior mode.
A closing pair inside a quoted string has no effect. Two consecutive
right braces outside a quoted string finish the scan.

The proof covers the ordered UTF-16 scan, including a pair split between
arbitrary chunks, and shows that any suffix after the first closer
preserves success. It takes the host's index of the next opening sequence
as an observation. Empty expression text and invalid expression syntax
can still fail later.

The position codes are zero for the trailing literal, one for a literal
gap, two for an expression and three for the end of input.
