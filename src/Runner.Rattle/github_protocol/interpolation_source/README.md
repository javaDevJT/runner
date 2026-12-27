# The synthesized expression as a whole

The loader has four routes. Code 0 is plain text or a quoted expression
that already collapsed to a literal. Code 1 is a directive. Code 2 is a
sole expression with no outside text. Code 3 is an interpolation that
requires synthesis. Mixing a directive with anything else is an error.

For route 3 the state is the number of argument expressions and the
width of the generated source. Supply escaped UTF-16 widths for literals
and trimmed source widths for expressions. The proof composes
[slot admission](../interpolation_policy/README.md) over arbitrary
partitions, including a prefix at the maximum length followed by a final
space. Adjacent expressions have two slots even with no gap between them.

Both readers check each expression first. Only the newer reader checks
the entire synthesized call at load time. On the legacy path the
generated call still has to parse if evaluated. The phase predicate is
about the generated syntax, not whether evaluation later succeeds.

These decisions assume consistent segmentation, context validation and
the platform's UTF-16 counts. The model does not convert every scalar
into a call. In particular a standalone collection reaches the target
schema [with its own kind](../interpolation_value/README.md).
