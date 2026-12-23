# Rendering a VSS resource route

The [Rattle scanner](src/lib.rt) reads the supplied template once and
keeps the complete path, the current segment and whether a parameter or
brace is pending. Its [invariant](proofs/Invariants.antt) covers every
unread suffix. Bytes are UTF-8 projections. Delimiters are ASCII.

With `a = x/y` and `b` empty, the C# default flags give these results.

| Template | Relative path | Rule |
| --- | --- | --- |
| `//{a}//{b}/{c}/` | `/x/y` | Skip empty segments and missing values |
| `before-{*A}.zip` | `/before-x/y.zip` | Strip one wildcard, look up without regard to ASCII case and preserve literals |
| `{{a}}` | `/{a}` | A doubled brace emits one brace outside a parameter |
| `{{{a}}}` | `/{x/y}` | A placeholder can be surrounded by escaped braces |
| `x/y{open/z` | `/x/y` | Discard an unfinished name and emit the preceding text |

Outside a parameter, a slash emits one slash followed by the current
nonempty segment. Inside, the first right brace ends the name. Substituted
bytes do not run through the scanner again. A slash in a value can survive
even when two slashes in the template would have collapsed.

[Prepare the dictionary](../route_keys/README.md) first. The default flags
do not escape the entire route or append unused keys. The
[final join](../uri_edges/README.md) appends the original query to the
path. The contract ends at the string given to the URI constructor.
[Explicit query arguments](../query_fields/README.md) are applied after
URI parsing. Fragment and percent normalization are host behavior.
