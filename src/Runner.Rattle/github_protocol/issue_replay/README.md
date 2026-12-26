# Retention on replay

An ordinary issue is considered when it is added to the owner. An
embedded issue first joins the shared collector, even when the owner
has already used its budget. At completion the owner replays that list
through the same retention check. The two lists in `selected` are already
partitioned by owner and ordered within each group.

The decision vector has one bit per input, preserving the original
indices and all associated data. Only errors, warnings and notices can
be retained. A retained item consumes exactly one slot of its own
severity. Its message and its infrastructure flag play no part in the
count. In particular an empty message can displace a later nonempty
one before any attempt to make an annotation.

The input lists represent a serial execution. A direct addition can
log even after its severity fills. Replay has logging disabled. The
smaller telemetry limit is a later, separate decision.
