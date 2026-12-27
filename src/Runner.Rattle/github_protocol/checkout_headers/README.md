# Git credential scope and lifetime

Both plugins use the same input prefix for UTF-8 and Base64 and issue
a mask command for the encoded payload. The reference encoder and
credential material are external. The proofs use arbitrary synthetic
text. The output describes placement and quoting, without asserting
that Git sends a particular header or that every logger redacts it.

The repository-specific preflight lookup is separate from the v1.1
authority setting. Checkout v1.0 constructs a request-wide header for
fetch and scopes the LFS and submodule options to the observed authority
when the token is nonempty. The authority observation is the result of
removing `PathAndQuery` from `AbsoluteUri` with ordinal replacement.
v1.1 writes the fixed GitHub setting even for an empty token and
constructs no additional header arguments. Its config call uses quotes.
The later state record holds the value without them.
