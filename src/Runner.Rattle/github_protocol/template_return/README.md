# Returning to the enclosing reader

Finishing a basic expression removes its wrapper and resumes the
original sequence or mapping. A basic key therefore exposes its
paired value. Finishing an insertion instead skips the original value
and resumes exactly two slots later, or at the end of the map.
The end of a root expression has no next child.

An internal loop continuation charges one event in addition to the
public read or move operation. A visible token exits before that
increment. A completed expanding read caches its work. A move from
the current state clears that cache and does a nonexpanding pass.
A move attempted after the reader is exhausted is outside this cache
transition.
