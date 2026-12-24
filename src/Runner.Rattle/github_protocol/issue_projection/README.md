# Workflow annotation file paths

A workflow warning, error or notice can name a file that does not
exist. The command path uses lexical comparison. A problem matcher's
search for checkout metadata belongs to a different operation.

[OutputManager](sources.tsv) chooses the explicit action container
when one is supplied. Otherwise it uses the job container. An action
lookup that misses leaves the path alone even if the job would have
translated it. Each lookup uses the [reverse mapping](../subject_mounts/README.md).
The caller supplies the two ordered tables. A host step has neither.

The production [prefix selector](../../record_rules/src/lib.rt)
must agree with the independent [Linux cut](../issue_metadata/README.md)
for all byte strings. The offset ends at the folder boundary and never
exceeds the file length. For valid UTF-8, equality through a slash
or through an exact folder ends on a character boundary. The byte
count can differ from the UTF-16 index while preserving the suffix.

| Input file | Workspace | Returned file | Write nonempty repository |
| --- | --- | --- | --- |
| Missing or empty | Missing | Original value | No |
| `/w/x` | `/w` | `x` | Yes |
| `/w` | `/w` | `/w` | Yes |
| `/wall` | `/w` | `/wall` | No |
| `/w//x` | `/w/` | `/x` | Yes |
| `/x` | Empty | `x` | Yes |
| `/x` | Missing | Command error | No |

A result of `None` means the projected properties are unavailable.
Inside a successful result, absent properties keep their own
`None` values. The caller supplies the original file and repository
properties after command parsing. An absent context repository uses
the same empty string as a blank value of length zero. A repository
made only of spaces is nonempty. The return contracts cover all
UTF-8 decoding outcomes. Invalid host or suffix bytes fail locally.
The later Results path filter can omit whitespace-only values.
Directory enumeration, source discovery, and actual transmission stay
outside this projection.

## Native projection

The [command handler](../../src/action_commands.rt) needs a configured
workspace and a nonempty file. The caller supplies the actual workspace
and a repository string. The [field selector](../../record_rules/src/lib.rt)
receives the cut, full length, and whether the repository is nonempty.
For every cut within the byte list, the [unmasked theorem](proofs/Lib.antt)
equates those choices with the independent comparison between a host
string and its suffix. It handles a zero cut and an exhausted suffix.

The native worker also checks for secret matches. A match on the raw
file keeps both properties unchanged. A match on the translated file
preserves the translated spelling in place of a shorter suffix and
still permits the repository update. This is a local precaution. The
contract takes the two match outcomes as inputs. It describes the
properties before final output masking.
