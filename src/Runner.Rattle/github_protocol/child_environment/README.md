# Environment grants for GitHub services

The [worker handlers](sources.tsv) look up the system connection and
read its data dictionary. The [grant proof](src/lib.rt) composes the
[unique endpoint](../bindings/README.md) with [action credentials](../job_access/README.md).
The decoder supplies two aligned sequences. At position `i`, the first
contains the endpoint and the second contains its `PipelinesServiceUrl`
and `GenerateIdTokenUrl`. Missing fields are empty. Selection is by the
same index for both, even when a different endpoint comes first.

The runtime pair and identity pair, when both present, have the same job
token. Only a nonempty pipeline override changes the runtime address.
A script can request an identity token without receiving the runtime
pair. Composite actions delegate these decisions to their children.

The policy for `actions_uses_cache_service_v2` and
`actions_set_orchestration_id_env_for_actions` uses `Variables.GetBoolean`.
After the Boolean parser's surrounding whitespace and NUL normalization,
only `true` ignoring ASCII case enables the feature. This excludes `1`
and `$true`. The script, container and Node handlers can receive the
orchestration ID. Only Node receives `ACTIONS_CACHE_SERVICE_V2=True`.

These are decisions to set variables. They assume an aligned decoder
and the original case-sensitive destination names on Linux. They do
not describe unrelated values inherited by a child process.
