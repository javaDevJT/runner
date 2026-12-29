# Ordered volume and port comparisons

The wrapper first checks whether each list is present. Present lists
must have equal lengths and match at every corresponding position with
[ordinal equality](../shadow_scalar/README.md). Duplicate observations
and null elements remain significant.

This is the comparison of evaluated declarations. The subsequent
[Docker port projection](../docker_port_policy/README.md) happens at a
different stage and cannot retroactively change this comparison.
