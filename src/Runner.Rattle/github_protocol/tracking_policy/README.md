# Production tracking decisions

`enabled` uses the same typed Boolean reader as ordinary job flags. Its
input is the text after the caller trims the surrounding whitespace and
NUL accepted by the runtime. The default is enabled. A missing field,
an empty string and the digit zero do not disable cleanup.

The field fold connects the native tracking decision to the original
procfs dictionary projection. An exact key must be followed by an equals
sign. Another exact entry replaces the previous comparison, including
a later mismatch. A different key leaves it unchanged. Each row carries
the observed result of comparing the value to the job marker. For ASCII
marker values both callers ignore case. Matching other Unicode strings,
decoding process files and making syscalls remain outside this proof.

The resulting marker decision feeds both requests. The original excludes
the executing worker and previously observed PID/name pairs. The native
side only permits a live adopted child with a bounded positive PID above
one. The proof keeps the two candidate sets separate.
