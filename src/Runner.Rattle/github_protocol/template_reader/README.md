# Template reader events

The root accepts a literal, sequence, mapping or basic expression. The
reader can construct a nested insertion state only when it has no extra
bytes to release on removal. The expression and literal subclasses
share the scalar token base.

Each probe observes the state after optional expansion. A match advances
to the next event. A matched scalar is copied by reference and collection
openings allocate empty output collections with source locations. Both
charge output bytes. An end has no output token. The event count covers
a completed probe and its immediate call to move the cursor. Expansion,
nested state creation and limit exceptions are accounted for separately.
