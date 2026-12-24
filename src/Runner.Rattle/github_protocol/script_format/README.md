# Script argument validation and path escaping

The handler requires the literal substring `{0}`. For example, a
format with only an alignment component does not satisfy the check.
Double braces around the literal marker still pass the substring
test. Successful formatting is a separate runtime observation.
The first return value of `template` is the extension and the second
is the format from the [shell tables](../script_templates/README.md).

For an action the generated filename includes a fresh GUID. The step
host translates the path before escaping. A hook supplies a nonempty
existing path. Both branches prefix every double quote in that path
with a backslash. Other bytes, including single quotes, are unchanged.

The format result is observed before writing the generated script.
The readiness gate ends at that write. It does not prove .NET format
parsing, operating system argument splitting or the success of
environment preparation and process launch.
