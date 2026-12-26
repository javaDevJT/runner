# Linux keys at the two object boundaries

The first call to `syntax_rules::json_member_key` preserves the exact
decoded string. The second produces an ASCII-lowercase comparison key.
This key is for indexing only. The [stored spelling](../json_binding/README.md)
remains the first name seen in that pass.

The proof shows that two folded keys are equal exactly when
`syntax_rules::expression_key` accepts the two strings as ordinary
dictionary keys. Both implications cover arbitrary character lists.
Every exact collision is also a folded collision.

This proves internal agreement for Linux's ASCII folding. The pinned
context uses .NET OrdinalIgnoreCase, which has additional non-ASCII
case pairs. U+00C9 and U+00E9 remain distinct in this local model.
Dictionary storage, string decoding, allocation and host traversal lie
outside these selectors. The [object model](../json_object/README.md)
uses explicit equality classes for the two ordered passes.
