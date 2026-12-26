# Composite name candidates

The upstream builder starts at attempt 1 and tries suffixes `_2`
through `_999`. It throws on the next attempt. Each candidate is based
on the original stem, with enough room left for the current suffix inside
100 characters. Its input here is an ASCII stem, so taking bytes matches
the UTF-16 substring.

`None` means there is no candidate. Zero is excluded because the loop
starts at one. The empty-builder fallback is `job`. The normal embedded
step path always supplied at least the two-underscore prefix.
