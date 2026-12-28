# Detail groups for action handlers

This is the inherited printer for [action references](../step_origin/README.md)
on the non-script paths. The script
handler overrides it. A post action prints the cleanup sentence by
itself. Other invocations open a group with the registry image, local
path, external action and revision, or a fallback title. The repository
test takes the result of the runner's self-alias comparison.

Input and environment counts are observed before selecting entries.
One empty input still causes a `with:` header, with no value line.
An empty environment value still gets a line. A single space qualifies
in both places. Each dictionary retains enumeration order.

These functions describe the upstream calls into the masked writer.
They produce no output side effects. The host must protect the line
before writing it to either log sink or the live feed. The specification
does not require exposing variable contents during local verification.
