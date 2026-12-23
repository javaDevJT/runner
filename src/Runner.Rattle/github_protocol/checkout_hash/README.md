# Commit words in the checkout input

Both repository plugins call the named `CommitHash` regex only for an
explicit ref and an empty version. The regex searches for a word of 40
or 64 hexadecimal characters. A slash can introduce a match within a
longer ref. An underscore keeps the preceding word open. A match selects
the **entire input ref** as the commit value.

The scanner consumes one classified symbol per regex character. The
caller supplies .NET word membership for nonhex characters. The ASCII
hex classifier reuses the JSON digit contract. Non-ASCII observations
use a nonhex representative with their actual membership. Regex timeout
and argument errors escape as validation failures before any match
decision is used. This package models successful classification and
search without running the regex engine.
