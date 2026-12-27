# Child action capabilities

The [rules](sources.tsv) model what the runner adds to the environment after resolving the system service endpoint. An omitted assignment leaves any preexisting variable untouched. The proof describes these assignments, including their credential source. It does not assert that a child can never receive a value through other inputs.

| Assignment | Shell | Node | Container | Source and condition |
| --- | --- | --- | --- | --- |
| `ACTIONS_RUNTIME_URL` and `ACTIONS_RUNTIME_TOKEN` | | yes | yes | System URL with nonempty `PipelinesServiceUrl` override, and system AccessToken |
| `ACTIONS_CACHE_URL` | | yes | yes | Nonempty `CacheServerUrl` |
| `ACTIONS_RESULTS_URL` | | yes | yes | Nonempty `ResultsServiceUrl` |
| `ACTIONS_CACHE_MODE` | | yes | yes | Nonempty `actions_cache_mode` |
| `ACTIONS_CACHE_SERVICE_V2` | | yes | | Literal `True` when `actions_uses_cache_service_v2` is true |
| `ACTIONS_ID_TOKEN_REQUEST_URL` and `ACTIONS_ID_TOKEN_REQUEST_TOKEN` | yes | yes | yes | Nonempty `GenerateIdTokenUrl` and system AccessToken |
| `ACTIONS_ORCHESTRATION_ID` | yes | yes | yes | `actions_set_orchestration_id_env_for_actions` and nonempty `system.orchestrationId` |

Before customer steps, an OIDC-enabled job waits for a job record update or one second, whichever arrives first. The action can then request an ID token. Network traffic initiated by arbitrary third-party actions remains outside the runner's own protocol.

The original GitHub dictionary starts with the system token and optional job name. Incoming context values overlay them. The runner masks a Base64 representation of the original token and only projects allowlisted strings or booleans to `GITHUB_<UPPERCASE-KEY>`. `export` proves the `token` key is excluded. `export_key` normalizes a scratch copy of the bytes, validates UTF-8 and applies that rule. The allowlist contains only ASCII identifiers. The proof covers ASCII case normalization. General Unicode ordinal comparisons remain outside the model.

The container login fallback requires the hosted-server setting, `ghcr.io` or `containers.pkg.github.com` and two empty registry fields. The resulting pair comes from `github.actor` and `github.token`. Login and pull are separate three-attempt operations. The container hook path can delegate provisioning after the same credential update. Docker and the hook own actual network behavior.

The built-in plugin IDs are `checkout`, `checkoutV1_1`, `publish` and `download`. The second one alone has a cleanup plugin. They are selected by a manifest's plugin field. Node implementations of similarly named actions execute independently.
