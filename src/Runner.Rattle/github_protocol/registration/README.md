# GitHub runner registration protocol decisions

This package specifies decisions the Linux x64 `actions/runner` makes while configuring and removing a runner, selecting credentials, exchanging GitHub tokens, and moving between OAuth issuers. The upstream reference is the read-only extraction at commit `55f52e57985ab40b2bce0e5747564787525abaae`. Source locations below are relative to that extraction's `src/` directory. `sources.tsv` maps every public Rattle decision to its upstream source range and behavioral obligation.

`src/lib.rt` is executable pure decision logic. Each public function has an exact contract against `specs/Lib.antt`. `proofs/Invariants.antt` proves cross-property claims about token selection, route selection, replacement, credentials, flags, removal, claims, and refresh. No function makes a network request or stores credentials. The deployment adapter must supply facts such as response status, credential scheme, or returned agent flags and then honor the proved decision.

## Configuration path and token inputs

`configure_path` routes URLs containing `codedev.ms` (case-insensitive) or any present `USE_DEV_ACTIONS_SERVICE_URL` environment variable to legacy VSS credentials. Other URLs take the GitHub registration route. The C# checks the environment variable against `null`, so an empty but defined value enables the development path. See `src/Runner.Listener/Configuration/ConfigurationManager.cs:138-186`.

For GitHub registration and removal, `GetRunnerTokenAsync` first checks for a nonempty PAT. If present, it requests a JIT token for `registration` or `remove` and masks the returned token. If no PAT was supplied, it uses the matching explicit registration or deletion token. A successful JSON token object whose `token` is missing or empty also falls back to the explicit token. A failed HTTP or JSON request propagates to the caller. The three-attempt HTTP behavior, immediate 404 failure, and randomized 1–5 second backoff are in `ConfigurationManager.cs:710-828`. The `--pat` help in `src/Runner.Listener/Runner.cs:1168` describes the connectivity check. It does not establish registration scopes. The runner leaves authorization to the server.

`runner_scope` and `jit_token_route` choose the API root from the parsed scope.

| Input path after URI parsing | Scope | Hosted API path | GHES API path |
| --- | --- | --- | --- |
| `{org}` | Organization | `{scheme}://api.{host}/orgs/{org}/actions/runners/{registration-token\|remove-token}` | `{scheme}://{host}/api/v3/orgs/{org}/actions/runners/{registration-token\|remove-token}` |
| `{owner}/{repo}` | Repository | `{scheme}://api.{host}/repos/{owner}/{repo}/actions/runners/{registration-token\|remove-token}` | `{scheme}://{host}/api/v3/repos/{owner}/{repo}/actions/runners/{registration-token\|remove-token}` |
| `enterprises/{enterprise}` | Enterprise | `{scheme}://api.{host}/enterprises/{enterprise}/actions/runners/{registration-token\|remove-token}` | `{scheme}://{host}/api/v3/enterprises/{enterprise}/actions/runners/{registration-token\|remove-token}` |

The path is split on `/` and `\\` with empty entries removed. Enterprise detection is case-insensitive. Any other number of segments throws. Hosted detection and path assembly are in `ConfigurationManager.cs:738-777`. The same entity-scope and hosted/GHES roots are used by `RunnerDotcomServer.cs:181-235`.

PAT JIT calls use `POST` with an empty body, HTTP Basic auth with base64 UTF-8 `github:{PAT}`, and `Accept: application/vnd.github.v3+json`. The retry header `X-Is-Retry: 1` appears after the first attempt (`ConfigurationManager.cs:778-828`). Both JIT and tenant requests add the host’s `User-Agent` values. The runner then sends the JIT token to the tenant exchange. Tenant credentials use `POST {scheme}://api.{host}/actions/runner-registration` for hosted GitHub or `POST {scheme}://{host}/api/v3/actions/runner-registration` for GHES, `RemoteAuth {runnerToken}`, a JSON body containing the original `url` and `runner_event` (`register` or `remove`), and `X-Is-Retry: 1` after the first attempt (`ConfigurationManager.cs:830-895`, `src/Runner.Common/Constants.cs:214-218`).

`GitHubAuthResult` carries `url`, `token_schema`, `token`, and `use_v2_flow`. `ToVssCredentials` requires nonempty `token_schema` and `token`. Only `OAuthAccessToken` (case-insensitive) is supported, and it becomes a non-prompting VSS access-token credential (`CredentialManager.cs:70-107`). The tenant URL is copied into runner settings by the caller. `use_v2_flow` marks runner-admin flow. The model keeps this token-result validation distinct from stored credential-provider names.

Non-admin configuration tests the tenant URL by connecting to VSS and fetching agent pools. Runner-admin flow skips that connection check because the tenant exchange has already validated the registration token (`ConfigurationManager.cs:177-186`).

## Group, create, replace, and flags

Runner-admin flow gets runner groups through GitHub. Legacy flow gets VSS agent pools. When one or more non-hosted groups exist, the requested name must match a non-hosted group case-insensitively. When none exist, the internal default is selected. Missing named groups and the absence of any default are separate failures (`ConfigurationManager.cs:214-250`).

The runner-admin APIs use `RemoteAuth {runnerToken}` and `User-Agent` on each request. Group listing is `GET {entity-actions-root}/runner-groups`. Same-name lookup is `GET {entity-actions-root}/runners?name={Uri.EscapeDataString(name)}`. Runner-admin create and replace both `POST {scheme}://api.{host}/actions/runners/register` for hosted GitHub or `{scheme}://{host}/api/v3/actions/runners/register` for GHES with an `application/json` body carrying URL, group ID, name, version, update-disabled and ephemeral flags, labels, and public key. Replace adds `runner_id` and `replace: true`. Deletion is `DELETE {entity-actions-root}/runners/{runnerId}`. Entity roots are `/orgs/{org}/actions`, `/repos/{owner}/{repo}/actions`, or `/enterprises/{enterprise}/actions`, prefixed by hosted `api.{host}` or GHES `/api/v3` as shown above. These calls use the three-attempt non-404 retry behavior and randomized 1–5 second backoff in `RunnerDotcomServer.cs:42-179`. Endpoint and query construction is in `RunnerDotcomServer.cs:42-107,181-235`.

New and replacement agents use the current runner version and OS description, a public key, and maximum parallelism one. Unless `--no-default-labels` is set, system labels include `self-hosted`, OS, and architecture. User labels are appended as user labels. Disabling default labels requires at least one user label. These are built in `ConfigurationManager.cs:640-708`. If `--disableupdate` or `--ephemeral` was requested but the returned agent does not carry that flag, configuration fails (`ConfigurationManager.cs:289-324,347-382`).

Runner-admin responses set `ServerUrlV2` and enable `UseV2Flow` for both create and replace. A `LegacyAuthorizationUrl` makes the legacy URL the primary authorization URL, enables auth migration, and stores the returned current authorization URL as `AuthorizationUrlV2`. The runner must parse the client ID as a GUID. It rejects the all-zero GUID and requires an authorization URL before persisting OAuth credentials (`ConfigurationManager.cs:289-324,347-382,391-424`). After that, a nonempty `ServerUrlV2` property overrides the returned setting, while `UseV2Flow` is only forced on when the property exists and is true. A false or absent property cannot clear the already enabled admin flow (`ConfigurationManager.cs:426-438`).

## Credentials and OAuth lifecycle

`CredentialManager` recognizes `OAuth` and `OAuthAccessToken` provider names case-insensitively and rejects unsupported names (`CredentialManager.cs:21-41`). A migrated credential file replaces the stored credentials only when it exists and its scheme equals `OAuth` with the C# case-sensitive string comparison (`CredentialManager.cs:43-65`). `OAuthAccessTokenCredential` requires a nonempty token and creates a non-prompting access-token credential (`CredentialProvider.cs:32-64`).

For `OAuth` credentials, the primary `authorizationUrl` is selected unless the caller allows V2, a nonempty `authorizationUrlV2` exists, and host auth migration is enabled. The OAuth token endpoint uses stored `oauthEndpointUrl` whenever that key exists. It falls back to the chosen authorization URL only when the key is absent. Thus an existing empty endpoint value is not replaced by fallback and will fail URI construction. The runner uses its stored RSA key, client ID and FIPS flag to construct client-credentials OAuth. Details of SDK token minting are delegated to the VSS SDK (`OAuthCredential.cs:25-54`).

Runner-admin flow selects the broker listener through `UseV2Flow` (`src/Runner.Listener/Runner.cs:393-404`). The broker loads baseline credentials and, when allowed, V2 credentials. An OAuth `invalid_client` token-request error outside migration mode, or an OAuth validation result of `invalid_client`, reports the runner registration as deleted and returns a failure that leads to reconfiguration. With migration enabled, session-creation exceptions defer migration for 60 minutes before normal retry handling (`BrokerMessageListener.cs:158-227`). Generic session retry and conflict behavior belongs to the sibling `sessions` specification.

An auth-migration event marks the broker connection for refresh. The next message-read path refreshes broker credentials with `allowAuthUrlV2: true`. The pending flag is cleared after a successful reconnect and remains pending if refresh fails (`BrokerMessageListener.cs:278-303,539-550`). Claim checks run every 100 minutes, only during auth migration, when both credentials are OAuth, and when the authorization URLs differ case-insensitively. Claim comparison proceeds only when both exchanged access-token values are nonempty. The expected claims are `owner_id`, `runner_id`, `runner_group_id`, `scale_set_id`, `is_ephemeral`, and `labels`. For a nonempty baseline claim value, a missing or unequal V2 value defers migration 60 minutes. Empty baseline claims are ignored (`src/Runner.Listener/Runner.cs:966-1079`). This library proves eligibility, access-token readiness, and the per-claim mismatch rule. Scheduling, JWT parsing, token retrieval and logging remain external.

## Removal and boundaries

Removal requires both configured settings and stored credentials to contact the server. Runner-admin removal obtains a removal token (PAT JIT or explicit deletion token) and deletes `.../runners/{runnerId}` using `RemoteAuth`. Non-admin GitHub removal exchanges the deletion token at the tenant endpoint with `runner_event: remove`, then connects to the VSS tenant and deletes the configured agent id if a same-name agent exists. Legacy VSS removal uses the configured provider directly. If either local settings or credentials is missing, server removal is skipped. See `ConfigurationManager.cs:527-611` and `RunnerDotcomServer.cs:103-107`.

Local cleanup removes `.credentials` and the RSA key together when credentials exist, and removes `.runner` settings independently when configured. `UnconfigureAsync` only reaches local cleanup after service and server-removal work returns. On Linux, an installed service causes the current implementation to throw “Uninstall service first” before the server or local cleanup path (`ConfigurationManager.cs:496-618`). This package models the route and independent file-presence actions. Service control and exception ordering remain external.

The model intentionally does not claim that PAT scopes are valid, that any GitHub/VSS endpoint is reachable, that an HTTP server honors flags, or that an OAuth provider issues tokens with expected claims. It abstracts wire paths as typed API root, scope, purpose, and event choices. Exact path templates, JSON fields, headers, and response schema are specified here. SDK token internals, network effects, secret masking, input prompting, service installation, and generic session retries remain outside this package.

## Checks and mutation target

Use the [protocol build instructions](../../../../docs/runner-github-protocol.md#reproduce-the-checks)
with target `//github_protocol/registration` for a focused check.
The [regression controls](../mutations.tsv) change the handling of a
missing runner and the test for an empty authorization client ID.
The PAT/JIT failure branch is also covered by the
[`pat_http_failure_does_not_fall_back` theorem](proofs/Invariants.antt).

## Credential refresh timing

`broker_refresh_transition` assumes the migration event precedes the flag
check. [The interleaving contract](src/lib.rt) also allows an event after
credentials load while the listener is awaiting the broker connection. A
successful reconnect then clears the flag unconditionally. A change after
that clear remains pending. This is a statement about ordering in
`src/Runner.Listener/BrokerMessageListener.cs:292-296,539-550` and
`src/Runner.Common/HostContext.cs:226-238,252-273`. It does not assume a
particular timer schedule or a different token value.
