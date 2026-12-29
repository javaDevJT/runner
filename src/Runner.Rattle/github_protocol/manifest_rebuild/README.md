# Rebuilding a loaded definition for comparison

A successful modern load may still fail while crossing the
[wrapper boundary](../manifest_bridge/README.md). The wrapper constructs
a new legacy definition. It copies name and description, converts the input
mapping, passes the existing deprecation dictionary through and finally
converts the execution object.

A container converts arguments and environment in that order. Its four hook
properties survive even though [comparison](../manifest_equality/README.md)
ignores them. A composite rebuilds [the step list](../manifest_children/README.md)
before its outputs. Node and other shared execution objects retain their
identity. The [order proofs](proofs/Lib.antt) use the observed failures of
these conversions and assume ordinary property access succeeds.
