# Quoted keys and values in expression JSON

The production selector for the three exceptional line separators agrees
with the [dependency assumption](../json_escaping/README.md). With the
remaining short escapes and C0 controls, the proof covers the encoded
width of every UTF-16 unit. Ordinary non-ASCII units have no extra cost.

An object member has two [reservations](../json_fragments/README.md).
With 28 bytes already spent on the opening brace, a first key consisting
of U+0085 and a value consisting of U+2028 consume another 94 bytes. A
later key has one extra comma, costing two more bytes. If the key exceeds
the available budget no value can be appended.

The result is specific to the expression writer. The other JSON encoders
used by transport and job files may have different escape settings.
