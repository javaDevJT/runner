# Legacy version segments

The reference parser splits at every dot and every hyphen. It keeps
empty segments. The parser accepts a trailing empty label or a fourth
value that looks numeric. The package constructor keeps just the first three numbers.

`shape` returns `None` for a rejected count and reports the presence of
the optional segment otherwise. An empty input is shown as a rejected
shape. The original null or empty input guard can reject it even earlier.
The split is on literal ASCII delimiters, represented as UTF-8 bytes.
Int32 parsing of the resulting fields is an independent observation.
