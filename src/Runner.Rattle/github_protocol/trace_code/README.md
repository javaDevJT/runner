# Completing a skipped timeline record

The [initial condition writer](../trace_buffer/README.md) supplies an
optional list of line tickets. A missing argument preserves the former
result code. A present empty list replaces it. This distinction matters
when the worker is shutting down before the condition is evaluated.

The [associativity proof](proofs/Lib.antt) applies to successive result
code observations for one record. Grouping them differently keeps the
last non-null value. The lemma makes no claim about unrelated fields,
a different GUID or the eventual arrival of a timeline update.
