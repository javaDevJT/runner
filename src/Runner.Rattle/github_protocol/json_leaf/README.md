# Scalar output from toJSON

After evaluating the argument, the writer tries a collection interface.
A traversable array or mapping goes to the collection writer. An
unsupported interface throws. A value with no collection interface
uses a separate scalar branch, including an opaque object rendered as
empty braces.

The proof checks the exact null and Boolean literals, selection of the
host's invariant G15 number spelling, and selection of the quoted string.
Even a non-finite number receives the number spelling without extra
quotes. The expression function is therefore not a promise of strict
JSON validity for all inputs.

The host supplies the observed number text and its length. For strings,
[escape widths](../json_escaping/README.md) count UTF-16 units
independently. The arithmetic assumes the supplied units describe the
selected string.
