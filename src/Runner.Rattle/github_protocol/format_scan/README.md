# Format string recognition

The scanner accepts UTF-16 code units, with one event per input unit and one final event. The index must have one or more decimal digits and fit in a byte. The [production digit check](../format_policy/README.md) rejects signs, spaces and overflow. Leading zeros are permitted.

In literal text, `{{` and `}}` each produce a single brace and finish a literal segment. A colon after the index opens a specifier. An opening brace inside the specifier is ordinary text. A pair of closing braces adds one character to the specifier. The first unpaired closing brace ends the slot. This is why `{0:}` has an empty specifier, `{0:}}` is malformed, and `{0:}}}` has a nonempty specifier that will be rejected later.

A slot event records its index, whether the specifier is nonempty and at most one following literal unit consumed while recognizing the delimiter. A pending closing brace can end a specifier at end of input. Other incomplete states yield a syntax error. Earlier segments stay ordered so the caller can report an earlier missing index or literal memory error first. There is no argument execution in this scan.
