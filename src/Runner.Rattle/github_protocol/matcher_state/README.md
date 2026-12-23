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
