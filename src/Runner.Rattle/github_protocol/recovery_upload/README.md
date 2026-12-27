# Unfinished upload effects

Only a missing timeline log causes a create request. Its new reference
is cloned before appending pages. The server-side path uses the literal
backslash in `logs\<record-guid>` even on Linux.

The page dictionary is indexed from one through its distinct key count.
A gap aborts recovery. In particular, keys zero and two give a count of
two but no key one. Each successful append and stream disposal precede
deletion of its page. A delete failure also stops the pass.

The final fold reports whether every record completed and whether a
single patch is due. Any earlier error can prevent registration of new
log references after page bytes were sent. No rollback is implied.
The directory listing, parsed GUIDs, responses and filesystem effects
are observations.
