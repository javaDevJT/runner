# Expression names in action metadata

Both template readers build a set of named values before parsing the expression. A Docker environment key or value can use `inputs`. A composite output value also admits `github`, `strategy`, `matrix`, `steps`, `job`, `runner` and `env`. A nested property such as `steps.build.outputs.package` contributes one root, `steps`. The [schema declarations](../template_requirements/README.md) determine these sets independently of the runtime selector.

The [membership and list proofs](proofs/Lib.antt) cover arbitrary names and lists of any length. They show that checking `inputs` first gives the same answer as searching the reader’s ordered declarations. This tests every syntactic root, including roots in branches that evaluation might skip.

Inputs are already parsed and normalized named-value tokens. The reader uses ordinal ignore-case lookup. The proof assumes canonical lowercase spellings for the ASCII identifiers. It leaves expression tokenization, functions, indexing and runtime context contents to their own checks. An empty list only discharges the named-value check.
