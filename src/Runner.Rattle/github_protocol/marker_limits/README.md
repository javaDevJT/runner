# Marker display and escape policies

The per-byte output of `command_rules::marker_escape` agrees with the
[ordered replacement model](../marker_property/README.md) for every
byte. Multibyte text passes through except for the five ASCII delimiters.
The property encoder is applied after the display cut.

The worker calls `stream_rules::utf16_prefix` with 1,000 for this field.
An induction over all scalar-width sequences proves that truncation is
reported exactly when their UTF-16 length exceeds that limit. The return
separates complete scalars from an optional extra high surrogate. A log
renderer may need a replacement character for that half. No console
ellipsis is part of this property.
