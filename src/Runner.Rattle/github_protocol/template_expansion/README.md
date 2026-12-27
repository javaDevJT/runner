# When a template expression expands

A cursor move clears the expansion flag and visits internal states
without forcing expressions. A later read can request expansion. A
completed expansion at that position short-circuits the next one.

Basic expressions dispatch by position. An insertion is meaningful only
as a mapping key. An insertion encountered at another child site reports
an error and is converted to text even in the nonexpanding pass. The
[reader entry check](../template_reader/README.md) rejects a root
insertion before this loop.

Only two closing collection wrappers disappear. A mapping spliced into
a mapping and a sequence expanded from a sequence item both skip the
matching opening. Returning a sequence from a root or mapping value
keeps both boundaries.
