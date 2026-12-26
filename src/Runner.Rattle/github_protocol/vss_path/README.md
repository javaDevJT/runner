# Route values for the 32 VSS methods

The [route proof](src/lib.rt) takes an operation, seven argument slots
and the route template supplied by the service. It uses only the
[property names](../vss_shape/README.md) declared by that method.
The [scanner](../route_template/README.md) can reorder or omit those
names or substitute one several times.

| Argument | Source |
| --- | --- |
| `poolId` | Zero for the all-pools lookup and delete overloads. Otherwise the configured signed pool ID |
| `packageType` | `agent` for both the update and the warning checks |
| `platform` | The package name generated during layout |
| `pipelineId` | 1 for both built-in artifact calls |
| `configType` | `runner` or `credentials` after the dispatch decision |
| Other arguments | Formatted method arguments in declaration order |

The example platform `linux-x64` is an input to the [examples](proofs/Lib.antt).
The source tree contains a placeholder for that generated string.
The signed integer model uses decimal characters and the ordinary minus
sign. The host supplies the other ToString results and the already split
base path and query.

A route property is separate from a [query field](../query_fields/README.md).
In particular, the example attachment path names the seventh through
third properties in a different order. The lookup keeps their identities.
