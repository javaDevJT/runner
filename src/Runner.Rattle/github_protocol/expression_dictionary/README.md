# Selecting the dictionary for an expression

The Linux worker creates a case-sensitive `env` context during initialization, per-step setup, composite execution and job finalization. A primitive index is converted to its string spelling. The selected dictionary decides how to compare it. For example, if both `A` and `a` are defined, `env.A` only reads `A`.

The [lookup proof](src/lib.rt) calls `syntax_rules::expression_key`. It distinguishes a missing entry from a present value whose handle denotes null. Search order is supplied after successful dictionary construction. An ordinary dictionary uses .NET ordinal comparison ignoring case, covered here for ASCII names. Exact comparison covers well-formed source strings represented as UTF-8.

[Logical operators](../logical_values/README.md) and [case selection](../expression_order/README.md) return the chosen operand. The proof carries its identity into an object table. Each dictionary identity has one comparer. In `(env || inputs).A` the environment comparer survives, whereas `(env && inputs).A` uses the input dictionary. The table contains no scalar identities.

The [compact decoder](../job_tokens/README.md) distinguishes ordinary type 2 from case-sensitive type 5 for any dictionary. The agreement proof calls `syntax_rules::context_comparer` and compares both the presence and kind of the comparer for every byte tag. Preserving this selection while traversing nested JSON is a separate obligation on the caller. The original's non-ASCII case folding, raw JSON identity, duplicate-key construction errors and conversion of non-string keys are separate from these lookup obligations.
