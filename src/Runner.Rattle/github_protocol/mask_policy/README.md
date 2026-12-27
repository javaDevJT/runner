# Linking the production mask policies

The [reference model](../mask_setup/README.md) follows the worker at
the [C# pin](sources.tsv). The [checked links](src/lib.rt) use the
shipping enum, budget and diagnostic decisions. Two **local policies**
are intentionally stronger than the observed reference behavior.

* The caller supplies decoded integers or normalized names. Only
  Regex selects compilation. Negative integers normalize to zero,
  preserving this decision. A missing type is decoded as zero. Unknown
  names are rejected. A null or missing value is the empty string.
* The budget is local to the replacement. The preceding sequence is the
  accepted unique regex hints. The byte aggregate includes the candidate.
  Non-regex, empty and duplicate entries add no work. Admission permits
  at most 64 patterns and 65,536 total UTF-8 bytes. A new pattern that
  would exceed either limit is rejected before compilation. The install
  decision separates a budget failure from a syntax failure.
* The reference worker may print input around an early JSON error before
  initializing its masker. The replacement limits what may pass through
  its phase diagnostic channel. The proof considers any fixed list of
  messages. Only a single failure exactly matching a member may be
  relayed, and the returned string comes from that list. The caller
  owns the list and must keep it independent of job data.

These checks do not establish the correctness of a JSON decoder, the
caller's aggregate byte count, the regex engine or all logging paths.
