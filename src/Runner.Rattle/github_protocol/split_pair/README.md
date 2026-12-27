# Two nonempty fields

Both [workflow command syntaxes](../commands/README.md) split each property on `=` with a count of two, removing empty entries. The runner applies the same operation with `:` to the proxy URI's decoded user information and to a trimmed bypass-list entry. No individual field is trimmed by this operation.

The model skips leading delimiters and the delimiters between fields. Once the second field has started, all subsequent bytes belong to it. For example, `=A==B=C` yields the fields `A` and `B=C`. The command parser requires two fields. An input such as `A==` yields only one and does not assign a property. A proxy split with one nonempty field uses it as the first component, even if the input began with a colon.

These are byte operations on ASCII delimiters in valid UTF-8 strings. The contract uses the semantics of the stated .NET overload. It assumes the caller has already chosen, trimmed or decoded the appropriate outer string. The [examples](proofs/Lib.antt) cover missing entries, repeated separators and retained separators in the final component.
