# Literal events in both YAML readers

Start after the YAML scanner has resolved a tag name, scalar style and text.
The legacy reader recognizes `tag:yaml.org,2002:string`. The replacement
reader recognizes `tag:yaml.org,2002:str`. They share the same other tag names
and literal grammars. Only explicit strings can override a non-plain style.
Quoted and block scalars without a tag retain their text.

An implicit plain scalar first matches null or a Boolean, then the
[integer and float grammars](../yaml_numbers/README.md). A failed conversion
after a numeric match is an error. A missing conversion for an ordinary
string has no effect. The model requires the host to supply the result of
the integer or double conversion and its invariant G15 rendering. It does
not prove floating-point formatting.

A definition accepting only strings converts null to the empty string,
Booleans to lowercase and numbers to that rendering. Requiring a nonempty
value tests the converted text. The pinned action schema uses an optional
empty string for a literal input default. A plain `1.00` with rendering `1`
therefore gives `1`, and a quoted `"1.00"` gives `1.00`. Tokenization, alias
expansion, expression evaluation and union definitions are separate decisions.
