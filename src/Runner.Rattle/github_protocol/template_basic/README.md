# Basic expression outcomes by position

A completed expression normally creates one child. An item returning
a sequence instead contributes its children to the surrounding
sequence. A sequence returned at the root or as a mapping value
retains its own boundaries.

| Position | Evaluation throws |
| --- | --- |
| Root | Read an empty string at the expression's source location |
| Sequence item | Finish the expression without adding an item |
| Mapping key | Skip both the key and its original value |
| Mapping value | Read an empty string at the expression's source location |

Every failure path records an error. Local recovery describes the
cursor while collecting diagnostics. A later error check can reject
the entire template. A null literal and an evaluator that returns
no token are different outcomes. The
[key converter](../template_result/README.md) can also diagnose a
nonprimitive result and still produce a key.
