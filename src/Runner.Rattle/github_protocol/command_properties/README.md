# Workflow command property boundaries

The two shipping selectors choose the property delimiter, whether to trim the entire suffix, and where the first non-`=` byte begins. Only the modern comma form trims the suffix. The legacy semicolon form preserves it. Both use `Split('=', 2, RemoveEmptyEntries)`.

The [proofs](proofs/Lib.antt) derive the maximal prefix from the production index facts. After dropping that prefix the caller splits once, drops the second run of separators and requires a nonempty value. The `equivalent` theorem connects this algorithm to the independent [four-state parser](../split_pair/README.md) for every byte sequence. For example, `=a==b=` yields key `a` and value `b=`. A suffix with only delimiters after the key is ignored.

The caller supplies valid UTF-8. ASCII separators occupy one byte and cannot occur inside a multibyte encoding. The proof ends before unescaping and dictionary insertion. It covers the shipping selectors and a model of their caller. A runtime call site still needs to use the result correctly.
