# Checkout input precedence

An absent or empty ref reads both workflow fields even for an external
repository. An explicit version bypasses [commit recognition](../checkout_hash/README.md).
The scanner consumes observations for the explicit ref. Its match selects
the whole ref as the version. The branch comes from the workflow for a
workspace checkout and defaults to `refs/heads/master` elsewhere.

Missing strings and null strings use the empty representative wherever
the caller tests only emptiness. The branch and version encode that same
convention. The repository identity comparison belongs to the
[workspace move](../checkout_move/README.md). Parsing an Int32 and
Unicode text classification are external observations. The recognized
flag vocabulary and GitHub owner names use ASCII. Whitespace survives
ordinary string inputs. No Git command runs in these functions.
