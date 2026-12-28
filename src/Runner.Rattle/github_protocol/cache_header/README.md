# Required fields of a location cache document

For a non-null document, an absent revision becomes −1 and an absent
expiration becomes the minimum UTC value. A failed conversion of a
present node invalidates the read. The default moniker needs a nonempty
string. A virtual directory needs a node but may have zero length.

The [document proof](proofs/Lib.antt) combines those distinctions
with the [cache flags](../cache_load/README.md). It assumes first-node
selection and XML conversions have already supplied their results.
A valid header alone cannot establish that a later service row parses.
