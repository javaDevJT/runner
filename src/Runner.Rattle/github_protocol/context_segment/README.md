# Generated composite context stems

`ConvertToSteps` adds a double underscore before appending the chosen
segment to an empty `ReferenceNameBuilder`. A digit or hyphen in the
source name therefore needs no extra guard. Letters and digits are
ASCII. Both halves of a supplementary character become underscores.

An induction over arbitrary UTF-16 sequences proves one output character
per input unit after the fixed prefix. Distinct-name allocation and
truncation happen later. Explicit IDs bypass this transformation.
