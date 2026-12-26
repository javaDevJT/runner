# Multiline problem matchers

The [reference](sources.tsv) scans each owner's patterns in descending
order so a line cannot both begin and extend one match. The first
pattern needs no predecessor. Successful intermediate captures are
stored in their own slots. Missing predecessors skip a pattern.
A failed active last pattern clears its predecessor. A complete
match stops the scan and resets all slots, except that a repeating
final pattern restores the immediately preceding match.

The [contract](src/lib.rt) checks the production advance decision and
its effect at any slot. Slot contents are abstracted by presence.
`capture` records the origin for any of the seven fields. An empty
earlier group wins over a later value. Severity and `fromPath` can
use a nonempty default at completion. Group zero is valid. The range
check uses the number of groups reported by the compiled expression.

A group of matchers is added to the root in configuration order.
An existing output manager processes each event by prepending the new
matcher, so it sees that group in reverse. A new manager gets root order.
Case-insensitive owner replacement keeps unrelated matchers. The
[proof examples](proofs/Lib.antt) include the two priorities and a
repeated match that preserves only the immediately preceding slot.
Regex compilation, capture text and event delivery are input observations.

Scripts, Node handlers and Docker action handlers have one output manager
per stream. The built-in plugin routes both streams to the same manager.
An issue match, including one dropped during issue conversion, resets
other owners within that manager. A change to an owner reaches every
subscribed manager. Handled commands otherwise leave partial matches
alone. A new manager starts with none.

The [production predicates](../../matcher_rules/src/lib.rt) determine
group order, stream slots and continuity in a sparse capture stream.
The `interleaved` theorem follows a match on stderr after a partial
match on stdout. A plugin clears the other owner. A Node handler
keeps the stdout match. `clears_other` checks arbitrary owner indices
and `retained` follows an unrelated stream across a gap. An offset gap
stands for one or more complete lines with no matching pattern. Under
that assumption a gap clears the current manager's partial matches.
The model requires the caller to preserve the stream of origin. It
cannot reconstruct separate managers after a combined log loses it.
