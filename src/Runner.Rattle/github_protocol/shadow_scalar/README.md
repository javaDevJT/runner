# Workflow scalar comparisons

Display names use ordinal string equality. Step conditions, timeout and
continue-on-error compare their typed values directly. IDs stand for
equivalence classes supplied by each field's equality operation.

For an environment URL, the wrapper compares the compact JSON strings
of the returned template tokens. A null reference contributes no string.
A non-null token can contribute the four characters `null`. A failed
serialization is a comparator exception, distinct from a discrepancy
reported by two successful serializations.

The credential check uses presence and equality bits only. Neither
credential material nor a diagnostic containing it enters the proof.
