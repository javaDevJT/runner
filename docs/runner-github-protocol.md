# Linux runner protocol with GitHub

This is the review guide for the [Rattle protocol specifications](../src/Runner.Rattle/github_protocol).
The reference is [actions/runner at `55f52e57985ab40b2bce0e5747564787525abaae`](https://github.com/actions/runner/tree/55f52e57985ab40b2bce0e5747564787525abaae/src).
The checks read the C# files, Node helpers and embedded JSON schemas as data.
They never build or run the original implementation.

**Start with the decision you plan to change.** Each package has a
`sources.tsv` mapping a function to the original file ranges and a behavioral
obligation, an independent contract in `specs/Lib.antt`, total Rattle functions
in `src/lib.rt` and proofs in `proofs/`. The [assignment proof](../src/Runner.Rattle/github_protocol/assignment/src/lib.rt)
is an example of how to compose decisions across packages.

For a refactor, use the [package index](#package-index) to find the
responsible rules, then [reproduce the checks](#reproduce-the-checks).
For a behavior change, first [follow an assignment](#follow-an-assignment)
or jump to the boundary in question.

| Question | Where to look |
| --- | --- |
| Which credential reaches GitHub? | [Credential map](#which-credential-goes-where), [service discovery](#how-a-vss-service-is-found), [response handling](#how-the-http-clients-read-a-response) |
| Who owns a job after interruption? | [Poll failures](#poll-failures-and-empty-responses), [dispatch and cancellation](#dispatch-cancellation-and-shutdown), [unfinished work](#shutdown-before-completion) |
| What can a workflow see or change? | [Expressions](#how-a-worker-evaluates-github-templates), [job environment](#from-the-host-environment-to-a-job), [step values](#how-steps-publish-values-and-actions-consume-them) |
| What does GitHub receive? | [Published steps](#from-action-output-to-a-published-step), [job outputs](#job-output-validation-and-completion), [queues](#from-worker-updates-to-github), [live console](#step-output-and-the-live-console) |

## What the evidence establishes

| Evidence | Scope |
| --- | --- |
| [Source pin](../src/Runner.Rattle/github_protocol/upstream.py) | Exact paths and contents of 818 C# files in eight source directories, two Node check helpers and the three embedded action and workflow schemas |
| [I/O coverage](../src/Runner.Rattle/github_protocol/boundaries.tsv) | 254 detected call sites, each classified once. Each of the 231 active sites falls within a source range of its named proof. The 23 unused SDK sites carry no proof claim. |
| [Direct operations](../src/Runner.Rattle/github_protocol/routes/routes.tsv) | 42 HTTP, WebSocket and tunnel operations linked to 45 distinct dispatch lines, with destination, verb, credential, path, query, request, response and decision owner |
| [VSS operations](../src/Runner.Rattle/github_protocol/locations/locations.tsv) | 32 runner operations across 19 resource IDs, plus 10 declarations kept separate as SDK-only |
| [Exception classes](../src/Runner.Rattle/github_protocol/exception_keys/classes.tsv) | 223 SDK exception classes with direct ancestors, 611 constructor declarations and five custom properties |
| [Exception translations](../src/Runner.Rattle/github_protocol/exception_keys/mappings.tsv) | 147 translations covering 19 dictionary keys and 128 attributes with 125 distinct legacy names |
| [Production calls](../src/Runner.Rattle/github_protocol/production.tsv) | 433 explicit links to 347 production functions. Removing a call, replacing it with a local table or moving it to another function requires review. |
| [Serialization inventory](../src/Runner.Rattle/github_protocol/members.tsv) | 1,157 annotated declarations, each assigned one [reviewed role](../src/Runner.Rattle/github_protocol/member_scope.tsv). Typed contracts cover 841 fields and 72 enum values. |
| [Callbacks and converters](../src/Runner.Rattle/github_protocol/callbacks.tsv) | 61 sites, 45 linked to contracts and 16 local parser sites kept separate. The guard also checks all 17 property types in both directions and 8 implicit connectivity fields. |
| [Job telemetry](../src/Runner.Rattle/github_protocol/telemetry.tsv) | 27 creation sites and 2 queue merges. Each maps to a contract covering the complete construction and append. |
| [Worker queue paths](../src/Runner.Rattle/github_protocol/deliveries.tsv) | 133 sites including 16 client calls. Each maps to the source range of a named proof function. |
| [Worker and plugin context methods](../src/Runner.Rattle/github_protocol/context_calls.tsv) | 116 sites including 99 calls. Each row names an operand, role and proof with a covering source range. |
| [Runner server methods](../src/Runner.Rattle/github_protocol/server_calls.tsv) | 64 methods, 87 direct calls, 4 forwards and 26 service lookups. The inventory distinguishes unused wrappers from internal overloads. |
| [Step telemetry](../src/Runner.Rattle/github_protocol/step_telemetry.tsv) | 71 references to 18 step fields and their owning list. The guard checks each field has a writer and tracks the three copies into a task result. |
| [Worker templates](../src/Runner.Rattle/github_protocol/templates.py) | 17 worker entry points reach 79 definitions, 83 property declarations and 339 context entries in three schemas and the SDK built-ins. |
| [Contract baseline](../src/Runner.Rattle/github_protocol/contracts.json) | 710 proof libraries with 3770 source-mapped functions. The guard reviews specification, signature, source map, additional theorem and table changes. |
| [Intentional regressions](../src/Runner.Rattle/github_protocol/mutations.tsv) | 7933 changes, each expected to fail a named return obligation in the changed function |

A call site can service many operations. A single operation can touch several
sites. The [scanner](../src/Runner.Rattle/github_protocol/surface.py) matches
known call expressions and constructors, including SDK paths that do not
execute on Linux. For each active call the guard matches its file and
line to the named function in that library's `sources.tsv`. A nearby
anchor or a different function in the same library cannot cover the
call. The file digests also catch changes outside the scanner's patterns.
The source links support review. They cannot establish that a human
translation of C# into a contract is correct.

**Production linkage matters.** [Flow](../src/Runner.Rattle/github_protocol/flow/README.md)
and [endpoint selection](../src/Runner.Rattle/github_protocol/bindings/README.md)
call the actual `service_rules`, `endpoint_rules`, `backoff_rules` and `policy`
libraries. [Listener decisions](../src/Runner.Rattle/github_protocol/controller/README.md),
[legacy PATCH](../src/Runner.Rattle/github_protocol/queue_patch/README.md) and
[job access](../src/Runner.Rattle/github_protocol/job_access/README.md)
also check results of the shipping policies for control messages, credentials,
task results, resources, archive access and child settings. Their results must
establish the cross-function contracts. The host, compact token, condition
and outcome specifications use the production `hosted_rules`, `syntax_rules`
and `outcome_rules` libraries. The polling proof exercises the retry
decisions in `wire_rules` over finite histories. The command, file and
masking proofs use `command_rules` and `file_rules`. The action proofs
check that `manifest_rules` and `workflow_rules` select compatible
handlers and runtimes. The child environment proof binds credentials
and optional variables through `child_rules` at the selected endpoint.
The startup, masking and matcher contracts check the production choices
for command input selection, worker diagnostics, mask boundaries,
matcher order and continuity within a stream. The annotation proofs
check the eight `record_rules` annotation decisions, including
container file projection, line comparisons and the log line fallback.
The [exception policy](../src/Runner.Rattle/github_protocol/exception_policy/README.md)
and [refresh policy](../src/Runner.Rattle/github_protocol/refresh_policy/README.md)
check the production selectors for SDK error identity, config response
content and wrapped values. A modeled behavior can still lack a
corresponding production call.

Other rules describe the reference behavior of the runner at a boundary.
A proof about a modeled decision applies to a production path once the path
calls that rule or a checked refinement, supplies the required observations,
and uses the returned decision. The [production inventory](../src/Runner.Rattle/tests/proof_inventory.py)
tracks which rules are used by the shipping code. The production call list
checks explicit qualified calls in the model, excluding comments and quoted
text. It cannot establish that a caller uses a return value correctly.

Use `--require-production-coverage` to check the other direction. The guard
reads the runner binary's direct policy dependencies with the
[production BUILD reader](../src/Runner.Rattle/tests/proof_inventory.py).
It enumerates public functions in each library and requires the same set of
qualified names in the reviewed call sites. A new unlinked function or a
stale name fails the check. Temporary mutation targets and the standard
library stay outside this set. This check assumes the current single-source
policy layout and rejects declarations it cannot account for.

Every protocol function needs its own negative control, including
each caller of a production rule. For example, if two callers renew a
job with different credentials, a broken argument in one caller can
leave the shared rule and the other caller unchanged.

Each named postcondition must refer to the result or to a mutable
argument's new value. A separate theorem can compare two reference
tables without examining a returned value. For example,
[command routing](../src/Runner.Rattle/github_protocol/command_routing/README.md)
checks table agreement separately and compares the returned route
with both tables. The guard checks these references syntactically.
Only the verifier checks the proposition.

The guard checks that each edit applies exactly once inside the
specified function. The negative proof run checks that the edit
breaks a named return obligation of that function. A function with
multiple branches may need several controls to cover them all.

The proofs reason about decoded values, typed errors, finite histories and
observed race outcomes. They do not verify actual HTTP bytes, JSON library
behavior, crypto implementations, the scheduler, subprocesses, filesystem
effects, arbitrary action code or the GitHub service. Consult the
[compatibility matrix](runner-compatibility.md) for deployment evidence
and the [build trust boundary](runner-rattle.md#what-the-proof-covers) for
the remaining assumptions.

### Reading the serialization inventory

The [classification check](../src/Runner.Rattle/github_protocol/member_scope.py)
assigns each attribute to one role. A field with two attributes can
contribute two declarations. The checks cover the named top-level
objects in both operation tables and selected nested types. The guard
also flags references to annotated types left entirely outside the
modeled set, including references inside collection types. Shared
names still require manual namespace review.

The worker's `CheckResult` has no member attributes. The
[field guard](../src/Runner.Rattle/github_protocol/dto.py) checks the
declaration order, types, UTC initializer and camel-cased keys in the
[connectivity model](../src/Runner.Rattle/github_protocol/worker_probes/README.md)
separately. Those eight properties are excluded from the attribute totals.

| Declarations | How to interpret them |
| --- | --- |
| 625 direct and VSS fields | Key names and default or null handling on service objects, including the signed artifact URL and expiry |
| 62 settings and nested fields | The data contract before a specialized converter changes the shape, including ten explicit ignores |
| 154 debugger fields | Exact JSON names, local null overrides and the outgoing serializer's global omit-null behavior |
| 72 enum values | Integral constants and declared names before formatter-specific casing |
| 160 workflow parser and expression attributes | Types used to interpret actions and workflows locally, including parser types with names shared by service objects |
| 22 local attributes and two plugin ignores | Trace configuration, issue matchers, setup info, worktree tracking, and two fields excluded at the plugin boundary |
| 11 instrumentation and 45 additional SDK attributes | Logging, timing, profile and other SDK classes outside the selected service models |
| Four overridden declarations | Runner group data members whose explicit JSON names are already checked in the incoming model |

Only the first four rows have typed declaration contracts. Classification
alone does not prove the behavior of a parser, a custom converter or an
unannotated property. For example, the C# completion code retains the
old environment token after rejecting a masked replacement. A worker that
always omits the URL on rejection makes a stricter choice. Verify the
caller before assuming that the two behaviors agree.

### How a declaration becomes a wire value

The [callback guard](../src/Runner.Rattle/github_protocol/callbacks.py)
tracks the methods that run before a write, after a write and after a
read. It also checks the type and item converter attributes and explicit
serializer registrations at the pin. Each mapped function needs a source
range covering the registration itself. The 45 links include 41
protocol or configuration sites, three optional SDK utilities and one
local container hook. The 16 other sites belong to the local expression
and workflow parsers. A class with the same name in one of those
parsers cannot supply the wire decoder.

Three examples show why declaration and converter checks work together.

* The runner builds the tenant and registration dictionaries inline.
  The registration contract binds each key to its source value.
  Replacement adds both `runner_id` and `replace`. A user label can
  share its name with a default label and still use a different type.
* An endpoint without a readiness value defaults to ready. The string
  `"false"` disables it, while `"false "` does not. An explicit
  `JobStarted` event name wins over a conflicting request or result.
* The property item reader prefers the exact `$type` and `$value`
  keys together. If either is absent it reads the first two values by
  position. The accepted names are compared with the dictionary in
  the original SDK. A round-trip theorem checks every declared type.
  For [scalar properties](../src/Runner.Rattle/github_protocol/property_values/README.md)
  the source guard converts C# size expressions, dates and floating-point
  literals into the same units used in the proof. It checks both signs
  before accepting a single magnitude interval.

## Follow an assignment

1. Register or import the runner and open a session. Poll the queue or the
   broker. Preserve the listener kind through migration. The kind determines
   whether an explicit message DELETE exists.
2. A blocked listener retains the job. An inline message already contains
   the job. A reference can request acknowledgement. A missing reference
   during acknowledgement ends an ephemeral run successfully.
3. A reference without a Run Service URL uses the configured server and
   primary credential on the legacy GET. A supplied URL selects a Run
   Service POST with the runner request ID and optional billing owner.
   A successful pull can reset the acquisition counter even if the
   returned job is null. The inner message determines the lease mode.
4. The first lease gate gives a stopped renewal task precedence over
   cancellation. Authenticated work requires a delivered job, a live
   grant and a unique usable system endpoint. A pending prefix cannot
   prove that a future grant will arrive.
5. Setup, child records, live console frames, persisted logs and the final
   job result have distinct delivery paths. A successful completion response
   alone does not establish that GitHub received the child records. A work
   directory failure can occur before the first setup child exists.
6. Drain queues, report the result and close the session as appropriate.
   Hosted shutdown, runner removal, one-shot completion and configuration
   refresh have distinct cleanup and restart behavior.

### Before the first poll

Two registration requests use dictionaries built inline in C#. The
[form proofs](../src/Runner.Rattle/github_protocol/registration_forms/src/lib.rt)
cover each key and its source value. The runner-admin request adds
`runner_id` and `replace` together when replacing an existing runner.
Its label objects have `id` zero, a name, and a `type` of `system` or
`user` under the default formatter. A user label sharing a name with
a system label still has a separate identity.

The [startup proof](../src/Runner.Rattle/github_protocol/startup/src/lib.rt)
counts the files written before the first failed just-in-time import
operation. A failure to hide a file occurs after the write. Loading user
agents and then VSS defaults completes setup. A supplied configuration
that fails cannot enter the ordinary startup path. The Linux environment
name check uses the first 21 bytes, so the runner can remove a key before
decoding its suffix or trimming its value.

The [Linux installation checks](../src/Runner.Rattle/github_protocol/installation_input/README.md)
preserve the full UInt64 agent ID and limit a nonnegative pool ID to
Int32. A decoded `.env` entry with no separator is ignored. `KEY=`
removes an environment variable and `KEY==` sets its value to `=`.
The [transport checks](../src/Runner.Rattle/github_protocol/transport_input/README.md)
connect the same parsed host bytes to both loopback tests before admitting
plain HTTP. They also check the curl input used for an Accept header.

[Settings](../src/Runner.Rattle/github_protocol/settings/README.md) and credentials
have separate primary and migrated reads. Their failures and fallback
rules differ. An alternate settings selection does not imply that the
legacy listener has reloaded the same file. Keep these decisions separate
when changing authentication or retry behavior.

The [session response proof](../src/Runner.Rattle/github_protocol/broker_creation/src/lib.rt)
separates an HTTP success from a usable session. For example, a broker
POST returning 204 lets the C# listener report success with a null
session. The next poll needs the session ID. The Rattle listener rejects
a missing ID earlier. A final 401 after the credential challenge enters
the [trial](../src/Runner.Rattle/github_protocol/broker_trial/src/lib.rt) as a failed session attempt.
A credential refresh alone takes no slot. Conflicts have their own
budget.

The [resend proof](../src/Runner.Rattle/github_protocol/http_policy/README.md)
ties the first 401 or 407 to one refresh using the same primary or
migrated credential source. The SDK additionally requests proxy
credential application on 407. Shutdown and an already spent retry
both suppress a local resend. A 403 or 409 reaches the outer trial
without consuming this retry. The proof leaves actual proxy negotiation
and token acquisition to the transport.

The original listeners can make a separate [credential validation request](../src/Runner.Rattle/github_protocol/validation_route/README.md)
inside a failed session attempt. They first apply their deletion and migration
rules. Validation reads [only the error field](../src/Runner.Rattle/github_protocol/oauth_diagnostic/README.md)
even if an access token is present. A validation exception escapes the catch.
Other replies return to the [original retry classifier](../src/Runner.Rattle/github_protocol/validation_result/README.md)
unless they indicate deletion. This models an upstream branch. The native
issuer currently collapses most other token errors before this decision.

### Package lookup, download and restart

The [catalog](../src/Runner.Rattle/github_protocol/update_catalog/README.md)
separates three requests that share the package location.

| Caller | Selection | Credentials and query arguments |
| --- | --- | --- |
| Legacy listener, empty target | First returned package | Runner connection, `$top=1`, `includeToken=True` |
| Legacy listener, nonempty target | Version in the route | Runner connection, `includeToken=True` |
| Legacy worker completing a job with updates disabled | Up to five versions | Job system endpoint, `$top=5`, `includeToken=False` |

The legacy listener compares the [returned version](../src/Runner.Rattle/github_protocol/update_versions/README.md)
to its running version, including for an exact request. A fourth
[segment](../src/Runner.Rattle/github_protocol/update_segments/README.md)
does not affect that comparison. The worker's [advice](../src/Runner.Rattle/github_protocol/update_advice/README.md)
uses the greatest version returned. For a failed job, one newer package
suffices. The separate old-runner warning counts same-major rows with
a greater minor, including duplicates. It requires two such rows.

The broker updater gets the version, URL, checksum and platform in the
message. It skips the catalog and local version comparison. The
[download loop](../src/Runner.Rattle/github_protocol/update_attempt/README.md)
makes up to three attempts. Only the legacy updater can send the package
bearer token. After the stream completes, a failed
[archive check](../src/Runner.Rattle/github_protocol/update_archive/README.md)
ends the update. The [debug mock](../src/Runner.Rattle/github_protocol/update_mock/README.md)
has a separate local-file path.

The [progress sequence](../src/Runner.Rattle/github_protocol/update_stages/README.md)
ends with a final notice even if no update is available. The legacy
listener drains its queue into the [update-state PUT](../src/Runner.Rattle/github_protocol/update_sender/README.md).
The [download notice](../src/Runner.Rattle/github_protocol/update_notice/README.md)
precedes the URL entering the queue. The URL and transfer details
[usually travel with the waiting notice](../src/Runner.Rattle/github_protocol/update_events/README.md).
If validation fails, the final notice can carry them along with the
exception. Treat those [trace fields](../src/Runner.Rattle/github_protocol/update_trace/README.md)
as sensitive. V2 prints the notices locally. Both clients wait for the
current job before pruning backups and generating the [Linux update script](../src/Runner.Rattle/github_protocol/update_install/README.md).

**Native installation has additional constraints.** The
[legacy listener](../src/Runner.Rattle/src/legacy_listener.rt) requests
no package token and uses the supplied target on an exact lookup.
Both native listeners use the [Rattle installer](../src/Runner.Rattle/src/self_update.rt),
which requires a newer canonical version, a checksum and a native
Linux x64 package manifest. The reference progress and installation
proofs describe upstream behavior. They do not establish that the
native installer accepts a distribution built for the C# runner.

### Reporting authentication migration

A subscribed change queues a timestamped entry and starts the
[reporter and claims checker](../src/Runner.Rattle/github_protocol/migration_sender/README.md)
if they have no assigned task. Each entry uses the runner's
update-state PUT with `currentState=RefreshConfig`. The migration reporter
owns a [retry queue](../src/Runner.Rattle/github_protocol/migration_queue/README.md).
It waits 60 seconds before draining entries. Each request has its own
30-second timeout. A failed entry moves behind any later arrivals.
Cancellation can skip the 10-second pacing delay and still allow
another attempt. The finite trace proof exhibits a repeatable failure
cycle after cancellation. It gives no guarantee of eventual shutdown.
The separate config-refresh sender makes a single attempt.

The [claims checker](../src/Runner.Rattle/github_protocol/migration_probe/README.md)
waits 100 minutes between attempts. It checks migration is enabled and
compares the two OAuth authorization URLs ignoring case. When they differ,
the baseline and alternate requests share a single 30-second timeout.
A failed credential load ends the checker. A token request exception
allows the loop to try again after the next wait.

For each of [six expected claims](../src/Runner.Rattle/github_protocol/migration_claims/README.md),
the first occurrence decides the comparison. An empty baseline value
skips the claim even if a later duplicate is populated. The first mismatch
in the configured order defers migration for 60 minutes. The checker uses
opaque value identities in the proofs. The original trace can contain
claim values and should be treated as sensitive.

### Registering or replacing a runner

The [token parser](../src/Runner.Rattle/github_protocol/command_tokens/README.md)
and [ordered argument history](../src/Runner.Rattle/github_protocol/argument_history/README.md)
explain which key and value reach configuration. A CLI key shadows its
environment counterpart even when empty. A nonempty argument consumes
both copies before validation. An invalid value then enters the
[prompt](../src/Runner.Rattle/github_protocol/prompt_values/README.md).
It cannot fall back to the old environment value. The
[reader](../src/Runner.Rattle/github_protocol/registration_arguments/README.md)
and [field defaults](../src/Runner.Rattle/github_protocol/registration_defaults/README.md)
separate missing values, raw whitespace and empty default strings.

The [group selection](../src/Runner.Rattle/github_protocol/registration_groups/README.md)
starts with the first internal row, which can be hosted. If any group
is self-hosted, its name must match the requested name or prompt result.
The first matching self-hosted row supplies the ID and exact spelling.
When every group is hosted, skip the prompt and take the first internal
row if available. A single group has no special exemption. The
[Linux predicates](../src/Runner.Rattle/github_protocol/registration_pool_policy/README.md)
must select the same row and decision on arbitrary finite lists of
decoded groups. A missing internal name allows the literal `default`.
An empty internal name is still present and can fail the required prompt.

The [VSS lookup](../src/Runner.Rattle/github_protocol/agent_requests/README.md)
searches pool zero and examines the first returned slot. A null first entry
means creation can proceed even if later entries contain agents. A match
requires replacement approval. Both writes go to the selected pool.

There are two different request formats. The GitHub registration endpoint
uses [a fixed set of fields](../src/Runner.Rattle/github_protocol/registration_forms/README.md).
For a VSS replacement, the listener updates the returned agent in place.
It replaces the authorization, labels, version, OS description, two flags
and maximum parallelism. The other twelve members retain their old values.
An existing [property or link map](../src/Runner.Rattle/github_protocol/agent_maps/README.md)
can therefore travel back to the service, even when empty. The
[field table](../src/Runner.Rattle/github_protocol/agent_body/README.md)
also explains when a new agent sends a default value or omits a member.

The [name check](../src/Runner.Rattle/github_protocol/registration_lookup/README.md)
distinguishes three values. Lookup uses the configured spelling, replacement
keeps the spelling from the selected row, and local settings retain the
configured spelling with the ID from the registration response. Source
selection takes the first row returned by the name query. The
[Linux guard](../src/Runner.Rattle/github_protocol/registration_write_policy/README.md)
also checks the returned name before replacement. Malformed lists need
care. A null object anywhere prevents the admin API's eager conversion.
The Linux admin adapter also rejects a non-object anywhere in the list.
A null first object in a decoded VSS list allows creation in C#. The
Linux VSS adapter refuses that first object and ignores subsequent rows.

The [retry proof](../src/Runner.Rattle/github_protocol/registration_attempt/README.md)
covers an interactive return to name and label selection after a declined
replacement or a failed write. Local label errors happen outside that
retry block. An accepted write still needs a valid
[authorization record](../src/Runner.Rattle/github_protocol/registration_reply/README.md).
The [save order](../src/Runner.Rattle/github_protocol/registration_save/README.md)
explains why a legacy connection failure can leave credentials without
settings, and a service script failure can leave both files.
These are source expectations. The native option parser, HTTP callers,
store and service installer need their own checks at these boundaries.

### How a VSS service is found

The [client list](../src/Runner.Rattle/github_protocol/client_area/README.md)
separates the direct Broker and Run Service paths from the VSS clients.
VSS selects an area from the requested type before resolving the
[implementation](../src/Runner.Rattle/github_protocol/client_types/README.md).
The cache key uses that area and the resolved type on one connection.
The raw connection uses only the resolved type on that connection.

On a miss, the SDK [waits for the key](../src/Runner.Rattle/github_protocol/client_wait/README.md)
and rechecks the cache. It can reuse a winner or try
[construction](../src/Runner.Rattle/github_protocol/client_activation/README.md).
The [first successful publication](../src/Runner.Rattle/github_protocol/client_loading/README.md)
survives later reads on a stable key. This assumes serialization of the
rechecks and excludes concurrent disposal. [Disposal](../src/Runner.Rattle/github_protocol/client_dispose/README.md)
marks the connection first, so a second call skips even after a cached
object threw. The VSS sign-out path resets both identity references
even when sign out fails.

The [connection request](../src/Runner.Rattle/github_protocol/connection_request/README.md)
can run before the client has discovered any resources. It preserves the
base query and sends one signed cache revision in both `lastChangeId` and
`lastChangeId64`. Revision −1 requests service information.

An [instance lookup](../src/Runner.Rattle/github_protocol/server_lookup/README.md)
can reuse memory, consult the [URL map](../src/Runner.Rattle/github_protocol/server_map/README.md)
or ensure a connection. On reconnect, the pinned SDK checks the
[previous identity](../src/Runner.Rattle/github_protocol/server_descriptor/README.md)
before changing the provider. The [map write](../src/Runner.Rattle/github_protocol/server_write/README.md)
can update memory without saving a file. Only a reported save and a
request for services trigger the [second check](../src/Runner.Rattle/github_protocol/server_reply/README.md).
A missing service-data object faults there. An object with absent or
empty definitions instead triggers another GET with revision −1.
The second response supplies service data. The original response still
owns the identities, server ID, owner and directory.

The SDK [opens cached XML](../src/Runner.Rattle/github_protocol/cache_access/README.md)
for both the server map and the local service definitions. A failed
load can leave a document assigned even if the helper disposed the
stream. A write has a separate [create fallback](../src/Runner.Rattle/github_protocol/cache_failure/README.md).
The helper starts at most eleven main attempts. A failed write can
also try a replacement stream in each attempt. Retry delays are
1 through 149 milliseconds.

The [service cache](../src/Runner.Rattle/github_protocol/cache_load/README.md)
rechecks freshness after acquiring its write lock. A missing document
leaves the dictionaries intact. A document without access mappings
disables disk caching after clearing the dictionaries. Only an enabled,
locally fresh cache can enter the [expired branch](../src/Runner.Rattle/github_protocol/cache_probe/README.md).
The host supplies actual disk outcomes and any delivered change event.

The [cache header](../src/Runner.Rattle/github_protocol/cache_header/README.md)
distinguishes absence from failed conversion. A missing change ID
defaults to −1. A malformed ID fails the read. An assigned client zone
still needs a [default mapping](../src/Runner.Rattle/github_protocol/cache_mapping/README.md).
The [service rows](../src/Runner.Rattle/github_protocol/cache_definition/README.md)
recognize three named URI settings. An empty path becomes null only
for FullyQualified.

A [reply](../src/Runner.Rattle/github_protocol/access_refresh/README.md)
can update the existing mapping object in place. A duplicate moniker
keeps its original spelling and owner. The last row supplies the
display name, access point and virtual directory. On
[reload](../src/Runner.Rattle/github_protocol/mapping_xml/README.md)
a fresh mapping starts with the empty GUID. The
[service writer](../src/Runner.Rattle/github_protocol/service_xml/README.md)
also keeps only major and minor API version components. It can omit a
display name that the next client read requires.

A [write failure](../src/Runner.Rattle/github_protocol/cache_commit/README.md)
can affect the next GitHub request. Suppose the clock reaches the
deadline while a valid connection exists. After a successful save,
a fresh cache can expire and force reconnect. After a caught save
failure, availability is false and the deadline alone cannot force
reconnect. When a request is needed, the SDK
[checks again under lock](../src/Runner.Rattle/github_protocol/cache_discovery/README.md).
A concurrent refresh can satisfy the request there. A later mapping
read can see a different expiry from the one that opened the lock.

1. Locate the service area. The [provider search](../src/Runner.Rattle/github_protocol/providers/src/lib.rt)
   can reuse a local, GUID or URL hit. A missing pointer for an ordinary
   area can send the lookup to the root. A [recorded absence](../src/Runner.Rattle/github_protocol/definition_cache/src/lib.rt)
   stops the search sooner than an unknown answer.
2. Select an address. The [zone lookup](../src/Runner.Rattle/github_protocol/access_mappings/src/lib.rt)
   tries the client mapping, the default and then the first location.
   Only a null result advances it. An empty string ends the search.
3. Find the operation GUID in the [resource catalog](../src/Runner.Rattle/github_protocol/resource_catalog/src/lib.rt).
   A missing catalog can require an OPTIONS request. An absent GUID in a
   populated catalog does not trigger another discovery.
4. Negotiate the [API version](../src/Runner.Rattle/github_protocol/api_version/src/lib.rt) from the
   requested version and the server's supported range. Capping the
   revision at zero can preserve a preview suffix. Downgrading the API
   version clears the requested revision and rechecks release status.
5. Bind the [declared route properties](../src/Runner.Rattle/github_protocol/vss_path/README.md)
   and substitute them into the server's [route template](../src/Runner.Rattle/github_protocol/route_template/README.md).
   A value can contain slashes. Missing values and empty segments can
   disappear. After URI parsing, add [query fields](../src/Runner.Rattle/github_protocol/query_fields/README.md)
   in source order and escape keys and values separately. A package
   request can therefore place `%24top` after a query already in the base address.
6. Assemble the [request plan](../src/Runner.Rattle/github_protocol/vss_request/README.md).
   The package warning and update paths share a method and resource ID.
   The warning uses the job's system credential and asks for five packages
   without a token. The listener uses its primary credential and requests a
   token for one package. A file download still negotiates before replacing
   the Accept header with its binary media type and fixed version parameters.

The [retry contract](../src/Runner.Rattle/github_protocol/request_priority/src/lib.rt) also models
the SDK's low-priority header. With three ordinary retries the budget
is four sends. A low-priority request with the same settings can make
forty sends, subject to cancellation and the other retry conditions.

### Which requests use a proxy

The listener resolves [environment names](../src/Runner.Rattle/github_protocol/proxy_settings/README.md)
before trimming addresses. A whitespace-only `https_proxy` can therefore
hide a usable `HTTPS_PROXY`. If both addresses are empty after trimming,
the constructor returns before processing `no_proxy`. Otherwise it
processes the full [entry list](../src/Runner.Rattle/github_protocol/proxy_entries/README.md)
even when neither address parses.

For an HTTPS request to `api.example.test` on port 443, the original
[host and port matcher](../src/Runner.Rattle/github_protocol/proxy_match/README.md)
accepts `.example.test`, `example.test:443` and `*:80`. The wildcard
wins before the port check. A restriction of `0443` differs from
`443`. The constructor drops [canonical IPv4 entries](../src/Runner.Rattle/github_protocol/proxy_octets/README.md).
URI loopback detection remains independent of the list.

The [route](../src/Runner.Rattle/github_protocol/proxy_route/README.md)
for HTTPS and WSS uses only the HTTPS address. Missing HTTPS configuration
means direct access even when an HTTP proxy exists. Ordinary requests use
[credentials associated with the proxy URI](../src/Runner.Rattle/github_protocol/proxy_credentials/README.md).
The [diagnostic wrappers](../src/Runner.Rattle/github_protocol/proxy_diagnostics/README.md)
can combine HTTP and HTTPS fields. Keep that behavior isolated when
changing how the listener sends credentials.

These rules describe the pinned source. The Linux replacement currently
sets a fixed [curl bypass list](../src/Runner.Rattle/src/http.rt) for
HTTPS and bypasses every proxy on its loopback-only HTTP path. Verify the
transport separately before relying on custom bypass entries.

### What a credential challenge can change

For a [challenge](../src/Runner.Rattle/github_protocol/challenge_headers/README.md),
check the credential type and each response header separately. A fixed
access token can treat a 302 as a challenge when the realm header has
even one empty entry. An OAuth grant instead looks for a bearer challenge
in one authentication header value. Combining two values can produce a
match that neither contains.

A [retry](../src/Runner.Rattle/github_protocol/token_replay/README.md)
can preserve the authorization header without supplying a token object
to the next send. With a fixed token and no prompt, the default refresh
returns null and the provider restores the failed object to its cache.
The raw handler can pick that object up again before the next request.
The VSS handler can send the retained header with a null token object.
This distinction affects [validation](../src/Runner.Rattle/github_protocol/token_validation/README.md)
on the next response, including whether to inspect
[`X-VSS-UserData`](../src/Runner.Rattle/github_protocol/token_subject/README.md).
The model uses object identities and decoded field observations. No
credential values enter the proofs.

The two handlers also [finish](../src/Runner.Rattle/github_protocol/challenge_finish/README.md)
differently. In the raw handler a final 407 reaches the caller. A final
401 raises an unauthorized exception and the handler disposes the response.
These rules assume the callbacks and message construction return normally.

### How the HTTP clients read a response

Identify the call site before interpreting a status or a body. These
contracts start after transport retries and credential handling.

The [client factory](../src/Runner.Rattle/github_protocol/raw_pipeline/README.md)
also determines who owns the HTTP handler. The broker and Run Service
reuse a connection. The Launch and Results clients own their pipelines,
with a no-op credential provider. A request for a signed URL and the
subsequent file upload are separate operations. An Azure SDK upload
leaves the raw HTTP pipeline. An HTTP PUT using the owned client still
does not attach the Results bearer to the storage request.

| Client | What the caller receives |
| --- | --- |
| [VSS](../src/Runner.Rattle/github_protocol/vss_reader/README.md) | A response selected by the declared SDK return type. Five list methods and config refresh read a wrapper's `Value` |
| [Broker and Run Service](../src/Runner.Rattle/github_protocol/raw_reader/README.md) | Six typed calls normalize successful status to 200. Completion preserves the actual status and skips success decoding |
| [Launch and Results](../src/Runner.Rattle/github_protocol/direct_reader/README.md) | A raw HTTP response. Each call decides whether to check status, read a JSON object or do both |

The [VSS guard](../src/Runner.Rattle/github_protocol/vss.py) reconstructs
the response theorem from all 32 active return signatures. The
[raw client guard](../src/Runner.Rattle/github_protocol/readers.py)
checks the four subclasses, 19 operations, helper type arguments,
error-body flags and corresponding dispatch equations. It also checks
that Launch chooses the original action conversion before considering
the newer 2xx, 422 and 429 rules. The Results metadata reader can
successfully deserialize JSON null and then fail when reading `Ok`.
The [direct reader](../src/Runner.Rattle/github_protocol/direct_reader/README.md)
keeps that failure separate from a formatter exception.

The [raw entity proof](../src/Runner.Rattle/github_protocol/raw_entity/README.md)
connects the production body selector to the SDK's non-HEAD rule. A
200 response with a syntactically valid job in `text/plain` still
yields a default reference. So do 204, missing type, missing content
headers and a declared zero length. An unknown length leaves decoding
possible. The [consumer proofs](../src/Runner.Rattle/github_protocol/raw_consumers/README.md)
follow a null broker message back to the poll loop without clearing
the error counter. They keep a null session distinct from an empty
session ID. Acquisition and renewal need a usable object, while
completion accepts a successful response with no body.

**Config refresh illustrates the difference between request and response.**
The POST sends a bare base64 string. Its response type is also a string,
which implements `IEnumerable`. A reply such as `{"value":"e30="}` reaches
the base64 decoder. A missing, null or empty value inside a wrapper causes
no write. A null wrapper fails. The production selection proof follows
these cases through the separate settings and credential checks.

**An HTTP error can change type more than once.** The [failure handler](../src/Runner.Rattle/github_protocol/vss_failure/README.md)
checks proxy status 407 before the file client's exception for other 4xx
statuses. A decoded envelope goes through [key and name lookup](../src/Runner.Rattle/github_protocol/exception_names/README.md)
and [inner exception construction](../src/Runner.Rattle/github_protocol/exception_unwrap/README.md).
Three legacy names have tied mapping versions. The first eligible owner
encountered wins. Assembly availability and enumeration order are inputs.
Only a VSS exception retains its outer identity here. For an ordinary
exception the SDK creates a service response exception. A present
[service error header](../src/Runner.Rattle/github_protocol/service_error/README.md)
takes priority over the exception message and reason phrase.

### Keeping the three listener connections separate

The legacy [runner server](../src/Runner.Rattle/github_protocol/runner_connect/README.md)
starts the generic, message and job-request connections together. It
waits for all three before acquiring the clients in that order. A
failed connection attempt can be retried. A failure to construct the
connection escapes that retry loop. The independent
[method table](../src/Runner.Rattle/github_protocol/runner_channels/README.md)
checks which flag each of the 32 VSS operations consults. Sixteen use
these connections. Other operations use separate clients.

A [token refresh](../src/Runner.Rattle/github_protocol/listener_refresh/README.md)
can refresh the message connection and reload credentials for a known
broker. The broker listener connects to its configured V2 server. A
migration event also sets a [pending flag](../src/Runner.Rattle/github_protocol/broker_rotation/README.md).
The legacy listener consumes that flag on a migration message. The
broker listener consumes it before its next receive. An explicit
token refresh alone leaves the pending flag unchanged.

### From a call site to a response

The [service inventory](../src/Runner.Rattle/github_protocol/server_calls.tsv)
tracks 62 declared methods across nine runner service interfaces and
the two inherited asynchronous disposal methods. Each implementation,
direct call and internal forward has a named proof and pinned source
anchor. Two pool overloads have only internal callers. The location
wrapper has no caller at this pin. The [source guard](../src/Runner.Rattle/github_protocol/server_calls.py)
checks the interface and implementation signatures and the known
receiver names. Both plan event calls must pass the job's scope, plan type,
plan ID and a locally constructed completion event, whether C# infers the
event type or receives it explicitly. This check of known source forms does not
infer dynamic calls or prove that control reaches each statement.

The [initialization proof](../src/Runner.Rattle/github_protocol/server_activation/README.md)
tracks the URI, connection and client independently. In the original
Run Service wrapper, failure while replacing the client can leave an
earlier client installed alongside a newer request URI. The proof
describes the result if that same object is subsequently used.

The [service lifetime proof](../src/Runner.Rattle/github_protocol/service_lifetime/README.md)
distinguishes 23 cached service lookups from three explicit creations.
The listener creates a fresh client on either job acquisition path, as
does the worker for its broker probe. A cached instance can survive a
failed reconnect, but the worker and dispatcher still await connection
before releasing it to the dependent operation.

Two runner methods delegate to another overload before sending.
The [forwarding proof](../src/Runner.Rattle/github_protocol/server_forward/README.md)
checks the connection and the arguments passed to the SDK. A configured
pool does not override pool zero for these calls. The same proof covers
the unused location wrapper separately from the SDK's own discovery.

The [direct request plan](../src/Runner.Rattle/github_protocol/direct_request/README.md)
uses one operation for the target, body, formatter, credential, headers
and reply. Its [authorization proof](../src/Runner.Rattle/github_protocol/direct_auth/README.md)
keeps runner OAuth, system endpoint credentials and the overlaid GitHub
context token distinct. For example, an empty action-specific token falls
back to `github.token`, even if the job endpoint has a different token.

The source check requires a [reviewed dispatch line](../src/Runner.Rattle/github_protocol/direct_request/sources.tsv)
inside each route. Two routes can share one send helper. Conversely, a
storage route can take a direct PUT or call the blob SDK. The check
requires both alternatives, including the separate final seal for an
SDK append. It checks the HTTP method in the sending client's own file
for generic sends. It cannot trace a dynamically constructed request.

The [VSS connection](../src/Runner.Rattle/github_protocol/sdk_connect/README.md)
can set up a credential prompt before fetching connection data. At a
[verb shortcut](../src/Runner.Rattle/github_protocol/sdk_verbs/README.md),
a type argument can describe the body to write. A legacy plan event uses
that form and expects no typed object back. [VSS forwarding](../src/Runner.Rattle/github_protocol/sdk_forward/README.md)
tracks headers, callbacks and who consumes the response. The
[raw overloads](../src/Runner.Rattle/github_protocol/sdk_raw_send/README.md)
separate the response itself from a typed value and its decoded errors.

The worker and listener can use two SDK settings objects. Their
[constructors and connection factories](../src/Runner.Rattle/github_protocol/handler_factory/README.md)
apply timeouts at different stages. The factory always overwrites
the cloned timeout, even when the runner has no environment override.
A [linked deadline](../src/Runner.Rattle/github_protocol/handler_deadline/README.md)
spans the authentication loop within a handler invocation. A new
outer retry creates a new invocation.

A [settings marker](../src/Runner.Rattle/github_protocol/handler_options/README.md)
on the request suppresses repeated header application. VSS adds its
session field before checking the activity fallback. The composed
proof shows why this fallback cannot overwrite the field on that path.
The [user-agent merge](../src/Runner.Rattle/github_protocol/handler_products/README.md)
preserves the original prefix and considers each subsequent candidate
against the growing list. [Language preferences](../src/Runner.Rattle/github_protocol/handler_locales/README.md)
preserve repeated nonempty names.

The [HTTPS setup](../src/Runner.Rattle/github_protocol/handler_setup/README.md)
consumes each eligible setting check on the first completed HTTPS
branch of a handler, even if the setting is absent. A fresh
[proxy wrapper](../src/Runner.Rattle/github_protocol/handler_proxy/README.md)
retains its own view of credentials. Assigning null has a different
effect from leaving that wrapper untouched. These models observe
configuration decisions with opaque labels and make no network calls.

Both paths [buffer an unknown-length body](../src/Runner.Rattle/github_protocol/sdk_buffer/README.md)
unless the request explicitly uses chunked transfer. A zero length is
known. The [client dispatch](../src/Runner.Rattle/github_protocol/sdk_invoker/README.md)
also preserves the choice to read just the headers for a streaming call.
The [response buffer setting](../src/Runner.Rattle/github_protocol/handler_buffers/README.md)
is initialized to 512 MiB on VSS. Raw declares the same number as
metadata, leaves its backing field at zero, and skips the incoming
buffering stage in this handler.
The [broker connectivity probe](../src/Runner.Rattle/github_protocol/probe_link/README.md)
uses its own WebSocket and has separate connection and cleanup failures.

### Poll failures and empty responses

The [credential dispatch proof](../src/Runner.Rattle/github_protocol/poll_failures/src/lib.rt)
shows why HTTP status alone cannot determine the retry. For an OAuth
grant a 401 or 302 needs a Bearer substring in a `WWW-Authenticate` value.
A fixed OAuth access token recognizes a 401 unconditionally and a 302
only with a federated realm. A raw request can retry a 401 or 407 once
when using credentials. Its final 401 prevents broker error decoding.
A 407 reaches the client once the retry is spent.

The [send budget](../src/Runner.Rattle/github_protocol/sdk_retries/src/lib.rt)
counts the initial request separately from retries. At normal priority,
an ordinary SDK connection can retry three times by default. A new token
client can retry five times, independent of the connection override. Its
[response policy](../src/Runner.Rattle/github_protocol/sdk_network/src/lib.rt)
also accepts 500 for retry. Both profiles honor the host-offline response
header. A nested request exception uses its status and cause chain.
An expired `Retry-After` date falls back to exponential delay, while a
zero delta still counts as a supplied delay.

The [OAuth parser](../src/Runner.Rattle/github_protocol/oauth/src/lib.rt)
sends HTTP 200 to the decoder. HTTP 400 also needs a JSON media type and
a known positive length. Reaching the decoder says nothing about whether
the body contains a usable token.

The [polling history proof](../src/Runner.Rattle/github_protocol/polling/src/lib.rt)
distinguishes SDK retries from listener retries. Inject five retryable
failures, an empty successful response and five more failures. The legacy
listener resets after the empty response and is on its fifth failure.
The broker skips the reset and propagates its tenth failure. Both use
the shorter delay through the fifth failure. The production sampler
must stay within the permitted range for every input, with the upper
endpoint excluded.

### Cleanup after polling

The [session proof](../src/Runner.Rattle/github_protocol/session_request/README.md)
follows two separate DELETE operations. A legacy listener can acknowledge
a message by deleting it. The broker uses a separate acknowledgement.
When the runner exits, the dispatcher shuts down before either listener
can delete its session. An empty GUID, missing session or revoked token
prevents the session request.

The difference matters during updates. A pending update exit code of 3
can be replaced by a session deletion error on a persistent runner.
A one-job runner catches that error and can return its update code of 4.
Disposal and local removal can still fail after that catch. The
[cleanup examples](../src/Runner.Rattle/github_protocol/session_request/proofs/Lib.antt)
exercise both updates and an earlier polling failure.

### Dispatch, cancellation and shutdown

The [dispatcher](../src/Runner.Rattle/github_protocol/dispatch_registry/README.md)
keeps a queue of job IDs and a separate map of active handles. Shutdown
and both self-updaters consume at most one queued ID, even if its map
entry has disappeared. A cancellation message looks up its own ID. A
match can count as [handled](../src/Runner.Rattle/github_protocol/dispatch_cancel/README.md)
even if the handle has already disposed its token sources. A miss during
an update or after accepting a one-job assignment retains the message.

Both protocols read the expiry while formatting a trace message
**before** they signal the first grant. A pool reply needs an object
with a value for its nullable expiry. The Run Service reply has a
non-nullable expiry. A [failed call and a null return](../src/Runner.Rattle/github_protocol/renewal_reply/README.md)
have different effects after a grant. A thrown pool call preserves
the last request. A null return overwrites it before the read fails.

Before the first grant the dispatcher allows five retries. Later
pool retries require a clock value strictly before the saved expiry
plus five minutes. The [request connection](../src/Runner.Rattle/github_protocol/renewal_channel/README.md)
asks for a 30-second send timeout when rebuilt. The first success
after errors sets it directly to 60 seconds. Only a readable first
pool renewal can supply a [reserved agent name](../src/Runner.Rattle/github_protocol/renew_name/README.md).
A nonempty ordinal change updates the in-memory name before the runner
tries to save it. A failed save leaves the new name in memory. The
[Linux renewal policy](../src/Runner.Rattle/github_protocol/renewal_policy/README.md)
also rejects names containing NUL before assigning an environment value.
The adapter updates the existing settings through a temporary file to
retain alternate credentials.

The [pool reader](../src/Runner.Rattle/github_protocol/lease_reader/README.md)
checks for a declared zero length before it checks the media type. A
response with unknown length and zero bytes can therefore behave
differently from one with `Content-Length: 0`. The distinction matters
when a job is already running.

| Observation after a pool grant | What happens before the next request |
| --- | --- |
| Readable response | Save the expiry and wait 60 seconds |
| Typed job-not-found or token-expired error | Stop renewal normally |
| Thrown call, usable prior expiry | Check the deadline, then refresh the client and wait only if time remains |
| Null reply, missing expiry or overflow when adding five minutes | Fault the renewal task |

The [failure rule](../src/Runner.Rattle/github_protocol/lease_fault/README.md)
and [renewal join](../src/Runner.Rattle/github_protocol/lease_join/README.md)
explain why two abandoned jobs can have different reports. On an
old plan, normal termination permits a final listener PATCH. An
exception at the join suppresses that PATCH. Earlier log recovery
can still have started, and the listener enters the notification
`finally` in either case.

The [history proof](../src/Runner.Rattle/github_protocol/lease_history/README.md)
counts startup signals across any finite sequence of pool observations.
It rules out a second release, even after a retry and a later grant.
[Timeout and release effects](../src/Runner.Rattle/github_protocol/lease_effects/README.md)
separate the HTTP timeout in seconds from the sampled wait in
milliseconds. The model starts with decoded UTC ticks and treats
clock readings and random samples as inputs.

At [startup](../src/Runner.Rattle/github_protocol/dispatch_start/README.md)
the listener checks the renewal task first. If that task is already done,
the result is Abandoned even when cancellation is also ready. A canceled
initial job write kills and joins the worker before returning Failed,
assuming cleanup succeeds. Neither path reaches the listener's finish
request. Cancellation before launch can reach it on an older legacy plan.

The original Linux worker starts with [two anonymous pipe handles](../src/Runner.Rattle/github_protocol/pipe_endpoints/README.md).
The listener passes its output handle first so the worker reads from
that end. Each message starts with two little-endian
[32-bit words](../src/Runner.Rattle/github_protocol/pipe_word/README.md)
for the tag and the encoded byte length. A [send](../src/Runner.Rattle/github_protocol/pipe_sender/README.md)
can leave only a tag when the UTF-16LE body exceeds 50,000,000 bytes.
A shutdown with an empty body still writes a length, requests a
zero-byte write and flushes.
An [await can observe cancellation](../src/Runner.Rattle/github_protocol/pipe_wait/README.md)
either through the token registration or through the operation itself.
Only cancellation of the first send enters the listener's special
cancel-and-join branch. An over-limit frame follows the ordinary fault
path.

The [read loops](../src/Runner.Rattle/github_protocol/pipe_reader/README.md)
handle short reads and zero-byte completions. The
[trace proof](../src/Runner.Rattle/github_protocol/pipe_trace/README.md)
allows a pause after any finite sequence of reads. An integer read
checks cancellation once more at exit. If cancellation stops the body
loop between reads, the decoder sees the whole buffer, including any
zero-filled tail. Cancellation in an awaited operation can instead
fail the read. The worker waits for the
[complete frame](../src/Runner.Rattle/github_protocol/pipe_frame/README.md)
before checking the tag. A [rejected first request](../src/Runner.Rattle/github_protocol/pipe_handshake/README.md)
can reach the listener as an invalid worker exit. Once a job is
running, a completed job takes priority over the second channel read,
including a failed read. This describes the upstream worker process.
The Linux replacement uses its own local handoff.

The upstream Linux worker can also [subscribe before seeding masks](../src/Runner.Rattle/github_protocol/notifier_lifetime/README.md)
when the operator enables the optional local VM socket. Its
[address](../src/Runner.Rattle/github_protocol/notifier_address/README.md)
contains native little-endian words. Each
[record](../src/Runner.Rattle/github_protocol/notifier_record/README.md)
uses a big-endian count of the serialized bytes. A
[partial write](../src/Runner.Rattle/github_protocol/notifier_stream/README.md)
resumes with the unsent suffix. A failed send abandons that record.
The [reader](../src/Runner.Rattle/github_protocol/notifier_channel/README.md)
can still dequeue another item before rechecking the outer cancellation
condition. These proofs use lengths and outcomes only. They describe an
optional local channel, with no evidence of delivery or of a GitHub API
request. This reader is separate from normal logging and masking.

The optional TCP job monitor has a different lifetime. The original
listener [assigns a socket before connecting](../src/Runner.Rattle/github_protocol/monitor_socket/README.md).
A failed connection can therefore leave a socket on which disposal
would attempt EOF. Once the dispatcher enters its monitored scope,
the [End attempt](../src/Runner.Rattle/github_protocol/monitor_writes/README.md)
needs only a configured monitor. A normal return from that one send
adds a two-second delay, even after a short write.

The native implementation requires an operator-configured IPv4 loopback
endpoint and valid job fields because Start carries a credential. It sends
End only after a full Start write and waits only after a full End write.
The [paired proof](../src/Runner.Rattle/github_protocol/monitor_pair/README.md)
identifies the different outcomes for missing credentials, failed Start
and short End. These are explicit local restrictions.

After the worker starts, the [first race](../src/Runner.Rattle/github_protocol/dispatch_watchdog/README.md)
selects its exit result, Abandoned on renewal loss, or Canceled. A failed
stop write can request a process kill. Only a later watchdog win opens
the path to recover paged logs. Reading the timeline also needs pages
and a legacy job server, even on a plan that uses a completion event.

An updater cancellation requests 60 seconds and leaves 45 before the
kill timer fires. The [direct shutdown path](../src/Runner.Rattle/github_protocol/dispatch_join/README.md)
can signal the worker without installing that timer. A separate 45-second
wait applies to a previous legacy request with a final result. These
proofs describe observed task outcomes. They leave an incomplete join
pending and make no eventual shutdown guarantee.

The [listener callbacks](../src/Runner.Rattle/github_protocol/listener_signals/README.md)
distinguish a key during configuration from shutdown after configuration.
Unloading outside configuration requests user cancellation and waits up
to 30 seconds, provided shutdown has not already begun. A configured
service receiving Ctrl-Break can request operating-system shutdown. These
contracts start at a delivered event and make no assumption about which
Linux signals trigger each .NET callback.

When a [shutdown frame](../src/Runner.Rattle/github_protocol/shutdown_delivery/README.md)
reaches a running worker, both the host and its linked job token are
canceled. An active worker shutdown callback adds a job error. A plain
job cancellation expires only the job token. An armed [root step callback](../src/Runner.Rattle/github_protocol/shutdown_steps/README.md)
assigns Failed and skips condition reevaluation on host shutdown. The
dispatcher can still complete the cancellation branch with Canceled or,
if it lost renewal, Abandoned.

The [packaged Node helpers](../src/Runner.Rattle/github_protocol/node_deadline/README.md)
try the socket before checking the local startup deadline. After a
connection miss, a live masking process can retry for up to 15 seconds
and a console transport for up to three. Connected regex requests
retain their separate two-second timeout.

### Stopping a process and publishing its result

The [call site](../src/Runner.Rattle/github_protocol/process_callers/README.md)
determines how cancellation works. The dispatcher starts a high-priority
worker and requests an immediate kill when its dedicated token fires.
The debug REPL also requests an immediate stop. Script, Node and plugin
invocations first try [graceful cancellation](../src/Runner.Rattle/github_protocol/process_signals/README.md).
On Linux the SDK sends SIGINT, waits up to 7.5 seconds after successful
delivery, then tries SIGTERM with a 2.5 second wait. A failed send skips
that wait. Completion stops escalation. The fallback checks whether
the process is still running before attempting to kill it.

For a running job the dispatcher first sends a cancellation message and
has a separate kill timer. A worker given five minutes has 285 seconds
before the timer expires. The minimum interval is 45 seconds. The
[timing proof](../src/Runner.Rattle/github_protocol/signal_policy/README.md)
links the Linux selector to that timer for every whole millisecond value
in its range. Linux sends SIGINT to the worker group and skips a second
SIGTERM wait. It keeps the leader ID reserved until final group cleanup.
The timer comparison leaves signal delivery and the starting instant open.

The [exit callback](../src/Runner.Rattle/github_protocol/process_readers/README.md)
can observe one or two readers before the last reader finishes. If the
reader tests the waiting flag just before the callback sets it, the
five-second timer can be the only completion signal. When the reader
sees the flag and finishes first, the scheduled timeout can still run.
The [output loop](../src/Runner.Rattle/github_protocol/process_exit/README.md)
always makes a final pass after completion. A snapshot delivers stderr
before stdout. Completion by timeout can leave a reader outstanding.

The [startup rules](../src/Runner.Rattle/github_protocol/process_start/README.md)
cover redirection, environment defaults and Linux priority adjustment.
The [input writer](../src/Runner.Rattle/github_protocol/process_input/README.md)
appends LF to each non-null payload, including empty input. This also
applies to a container hook request or a serialized plugin context.

The [ordinary step](../src/Runner.Rattle/github_protocol/process_steps/README.md)
can see a nonzero return, a strict plugin failure or a cancellation
exception. Step-only cancellation is a timeout. Other cancellations
remain Canceled. The worker merges command results before evaluating
continuation. The proofs cover the SDK decisions at the pin. They leave
host process groups, PID reservation, bounded native capture and actual
signal delivery to the Linux adapter and its integration checks.

### Which processes qualify for cleanup

The [job extension](../src/Runner.Rattle/github_protocol/orphan_snapshot/README.md)
sets `RUNNER_TRACKING_ID` before the first snapshot unless `process.clean`
parses as false. It records PID and process name together, ignoring case.
The final scan skips the worker and previously seen pairs. A reused PID
with a different process name can qualify for inspection.

On Linux the [procfs reader](../src/Runner.Rattle/github_protocol/orphan_environ/README.md)
uses the last matching key. A later mismatch overrides an earlier match.
The [fallback](../src/Runner.Rattle/github_protocol/orphan_ps/README.md)
runs `ps` only when the procfs directory is absent. It takes the first
occurrence of the variable name anywhere in the command text and skips
one more UTF-16 code unit. The [observation rules](../src/Runner.Rattle/github_protocol/orphan_observer/README.md)
distinguish missing data, a failed read, a requested kill and a failed kill.

The [native decisions](../src/Runner.Rattle/github_protocol/tracking_policy/README.md)
use the same last-key rule for environment fields. Native cleanup restricts
termination to a live adopted child within the permitted PID range.
The marker comparison, actual process identity and the effects of signals
are observations. The proof describes which requests a worker may make.

### How a worker evaluates GitHub templates

The [reader](../src/Runner.Rattle/github_protocol/template_reader/README.md)
exposes scalar and collection events. The
[cursor](../src/Runner.Rattle/github_protocol/template_cursor/README.md)
alternates keys and values in each mapping. A
[skip](../src/Runner.Rattle/github_protocol/template_motion/README.md)
checks the current position before bypassing the child's nested events.
The [expansion loop](../src/Runner.Rattle/github_protocol/template_expansion/README.md)
can defer evaluation until the caller asks for the value.

An expression returning a sequence can have two different effects.
As an [item](../src/Runner.Rattle/github_protocol/template_items/README.md)
it adds its children in order. At the root or as a mapping value it
keeps its own sequence boundaries. The
[Linux projection](../src/Runner.Rattle/github_protocol/template_projection/README.md)
selects this behavior using the original item kind after evaluation. A
[mapping insertion](../src/Runner.Rattle/github_protocol/template_splice/README.md)
skips both inner boundaries and
[resumes](../src/Runner.Rattle/github_protocol/template_return/README.md)
on the next outer key. The
[conversion](../src/Runner.Rattle/github_protocol/template_result/README.md)
and [recovery rules](../src/Runner.Rattle/github_protocol/template_basic/README.md)
distinguish a real null from a failed expression. The caller can reject
the completed template after collecting errors.

Each [token charge](../src/Runner.Rattle/github_protocol/template_size/README.md)
counts UTF-16 text separately from the object that owns it. The
[budget](../src/Runner.Rattle/github_protocol/template_budget/README.md)
distinguishes exceeding a configured limit from an arithmetic overflow.

The worker receives job and step tokens from the service. An action can also
supply its own manifest. To trace one of these values, start with the
[worker method](../src/Runner.Rattle/github_protocol/template_methods/README.md).
The method selects a primary SDK definition and, when comparison is enabled,
a second definition. The primary result or exception determines the worker's
behavior. Differences can produce [diagnostics](../src/Runner.Rattle/github_protocol/comparison_policy/README.md).

The [schema check](../src/Runner.Rattle/github_protocol/templates.py) starts from
12 job and step entry points and five action methods. It follows property
types, loose keys and values, alternative types and sequence items. It reaches
25 action definitions, 22 legacy workflow definitions and 25 comparison
workflow definitions. Seven shared SDK definitions account for the rest.
This is the subset that the worker consumes. Server-side workflow planning
is outside that boundary.

* [Expression scope](../src/Runner.Rattle/github_protocol/template_scope/README.md)
  accumulates available names and functions along a definition path. A
  declared name, a supplied null and an absent registration have different
  meanings. The worker can supply nulls or placeholder functions for a job
  evaluation. An action manifest depends on the supplied context.
* [Mapping dispatch](../src/Runner.Rattle/github_protocol/template_mapping/README.md)
  compares literal names for duplicates before looking up exact schema
  properties. A fresh named match narrows the candidates. When the mapping
  closes, [several surviving definitions](../src/Runner.Rattle/github_protocol/template_closure/README.md)
  cause an ambiguity error. An expression key can postpone a required-field
  check while leaving the ambiguity error intact.
* The two pinned expression readers share
  [token boundaries](../src/Runner.Rattle/github_protocol/lex_scan/README.md),
  [operator lookahead](../src/Runner.Rattle/github_protocol/lex_operator/README.md)
  and [single-quote escaping](../src/Runner.Rattle/github_protocol/lex_quote/README.md).
  [Whitespace lookahead](../src/Runner.Rattle/github_protocol/lex_lookahead/README.md)
  uses the SDK's character classification. A period can
  begin a number or select a property, depending on the preceding token.
  A leading sign enters the number reader. The
  [ordinary decimal grammar](../src/Runner.Rattle/github_protocol/lex_decimal/README.md)
  admits `+1` and `01`. The [conversion model](../src/Runner.Rattle/github_protocol/lex_number/README.md)
  takes the floating-point and integer conversion results as inputs.
* A dot turns a legal [keyword](../src/Runner.Rattle/github_protocol/lex_words/README.md)
  into a property name before testing reserved words. The
  [predecessor lists](../src/Runner.Rattle/github_protocol/lex_order/README.md)
  rule out `true.foo` and `'x'[0]`, while `(true).foo` can reach
  lookup. The innermost [open delimiter](../src/Runner.Rattle/github_protocol/lex_nesting/README.md)
  determines whether a comma separates arguments. The
  [end check](../src/Runner.Rattle/github_protocol/lex_finish/README.md)
  distinguishes empty input from an unfinished expression. The
  [combined checks](../src/Runner.Rattle/github_protocol/lex_admission/README.md)
  reject an initial `!=` as a single invalid infix operation. These are
  reference rules for reviewing the Linux parser.
* The [operator table](../src/Runner.Rattle/github_protocol/lex_precedence/README.md)
  separates unary `!` from inequality. While pushing an operator the
  [reduction loop](../src/Runner.Rattle/github_protocol/lex_reduce/README.md)
  stops at the first opener, separator or lower precedence. A call
  [restores argument order](../src/Runner.Rattle/github_protocol/lex_arguments/README.md)
  before checking its size. A logical operator
  [flattens a child](../src/Runner.Rattle/github_protocol/lex_children/README.md)
  only for `&&` inside `&&` or `||` inside `||`. Both sides keep
  their original order and multiplicity.
  [Node construction](../src/Runner.Rattle/github_protocol/lex_nodes/README.md)
  distinguishes a property spelling from a named value. The
  [operand stack](../src/Runner.Rattle/github_protocol/lex_flush/README.md)
  retains the call receiver underneath the arguments.
* The Linux lexer supplies
  [character observations](../src/Runner.Rattle/github_protocol/lex_characters/README.md)
  for whitespace, numeric boundaries and radix digits. The
  [whole-input proofs](../src/Runner.Rattle/github_protocol/lex_projection/README.md)
  use those decisions to find the next visible unit without consuming
  it and to validate every digit after a lower-case radix prefix.
  Unicode decoding and the .NET character table remain assumptions.
* Linux [identifier parsing](../src/Runner.Rattle/github_protocol/lex_identifier/README.md)
  distinguishes a literal from a property of the same spelling.
  [Postfix access](../src/Runner.Rattle/github_protocol/lex_primary/README.md)
  then depends on whether the preceding operand is a bare literal,
  a completed group, a completed call or a name.
* The parser checks [function names](../src/Runner.Rattle/github_protocol/expression_calls/README.md),
  [argument counts](../src/Runner.Rattle/github_protocol/expression_limits/README.md),
  21,000 UTF-16 units and [50 tree levels](../src/Runner.Rattle/github_protocol/expression_tree/README.md).
  An operand skipped at evaluation time still has to parse. Linux also caps
  parser recursion independently. A parenthesized group consumes recursion
  without adding a node.
* [fromJSON](../src/Runner.Rattle/github_protocol/json_reader/README.md)
  selects the classic reader on the worker. The classic
  [converter](../src/Runner.Rattle/github_protocol/json_tree/README.md)
  starts at depth one. At depth 100 the converter renders a string.
  For an object it applies two [ordered writes](../src/Runner.Rattle/github_protocol/json_object/README.md)
  with different key comparisons. For example, `{"a":1,"A":2,"a":3}`
  yields a single property `a` with value 2. Json.NET preserves the
  slot of each exact key, then the ordinary context preserves the
  earliest spelling and the last value among the remaining matches.
  The [Linux key proof](../src/Runner.Rattle/github_protocol/json_member/README.md)
  equates the index and lookup rules for ASCII case folding. It
  leaves .NET Unicode folding as a documented difference.
  [Wildcard and member access](../src/Runner.Rattle/github_protocol/json_lookup/README.md)
  use the final dictionary. A wildcard also includes null entries.
  The optional strict reader [keeps the first value](../src/Runner.Rattle/github_protocol/json_binding/README.md).
* [Comparison coercion](../src/Runner.Rattle/github_protocol/comparison_coercion/README.md)
  reaches a fixed point after at most two conversions. The
  [numeric rules](../src/Runner.Rattle/github_protocol/comparison_number/README.md)
  distinguish a converted null or Boolean from an invalid number.
  The [comparison result](../src/Runner.Rattle/github_protocol/comparison_result/README.md)
  determines the [six relational operators](../src/Runner.Rattle/github_protocol/comparison_operator/README.md).
  A NaN satisfies neither inclusive comparison. Two strings keep
  string comparison, even when both look numeric.
* [Object identity](../src/Runner.Rattle/github_protocol/comparison_identity/README.md)
  survives direct lookup and logical selection. In particular,
  `github == github` is true. Independently created JSON objects
  remain distinct. The [Linux path proof](../src/Runner.Rattle/github_protocol/collection_path/README.md)
  uses resolved context slots for these identities.
* An [index on a scalar](../src/Runner.Rattle/github_protocol/index_demand/README.md)
  skips its computed key. Even an empty collection evaluates that key.
  A wildcard produces a fresh filter but keeps the original references
  to its members. For [array membership](../src/Runner.Rattle/github_protocol/array_contains/README.md)
  through a filter, every [projected slot](../src/Runner.Rattle/github_protocol/filter_path/README.md)
  must agree with the candidate. A sibling at the same depth does not qualify.
* A [computed index](../src/Runner.Rattle/github_protocol/index_binding/README.md)
  on a scalar skips its key. A wildcard on the same scalar produces an
  empty filter. The [next lookup](../src/Runner.Rattle/github_protocol/index_chain/README.md)
  evaluates its key even when that filter has no rows.
* [toJSON](../src/Runner.Rattle/github_protocol/json_walk/README.md)
  visits nonempty collections in order. It writes a
  [scalar](../src/Runner.Rattle/github_protocol/json_leaf/README.md)
  or an empty collection without pushing a frame. The worker accounts for
  [each fragment](../src/Runner.Rattle/github_protocol/json_fragments/README.md)
  with [its punctuation](../src/Runner.Rattle/github_protocol/json_layout/README.md)
  included. Quoted keys and strings use a separate
  [dependency assumption](../src/Runner.Rattle/github_protocol/json_escaping/README.md)
  for escaping. In particular,
  [three line separators](../src/Runner.Rattle/github_protocol/json_encoding/README.md)
  use six UTF-16 units each.
* [Invariant G15](../src/Runner.Rattle/github_protocol/expression_decimal/README.md)
  takes the rounded exponent and the retained digit count. Only the
  newer evaluation result rewrites negative zero to positive zero.
* The template reader assigns [source IDs](../src/Runner.Rattle/github_protocol/template_files/README.md)
  before attaching a [location](../src/Runner.Rattle/github_protocol/template_location/README.md)
  to an error. It tracks quotes while finding a
  [closing delimiter](../src/Runner.Rattle/github_protocol/template_delimiter/README.md).
  A [quoted literal](../src/Runner.Rattle/github_protocol/template_literal/README.md)
  can be folded during loading. An [insert directive](../src/Runner.Rattle/github_protocol/template_directive/README.md)
  must occupy the entire scalar.
* [Mixed text](../src/Runner.Rattle/github_protocol/interpolation_source/README.md)
  becomes one format call. Its source includes
  [escaped literals](../src/Runner.Rattle/github_protocol/interpolation_literal/README.md)
  and at most [254 substitution slots](../src/Runner.Rattle/github_protocol/interpolation_slot/README.md).
  The [worker checks](../src/Runner.Rattle/github_protocol/interpolation_policy/README.md)
  the final literal against the same limit. In a string-only action input,
  [a mapping](../src/Runner.Rattle/github_protocol/interpolation_value/README.md)
  can render as `Object` inside text but fails as the sole expression.
* In [format expressions](../src/Runner.Rattle/github_protocol/format_render/README.md),
  the builder checks slot syntax, argument range and literal costs before
  reading any lazy argument. Each slot is evaluated at most once. Each use
  of its nonempty text counts toward the 10 MiB worker budget. The model
  accepts UTF-16 template units and the outcome and width of each possible
  substitution. It checks error precedence, charge and actual read order.
  Conversion of expression results to strings is a host observation.

The guard compares the projected schema equations with the three pinned
JSON resources and SDK sources. The proofs cover the modeled transitions
and the production decisions they call. Token decoding, complete parse
tree construction and applying a decision at the right call site still
depend on the caller.

### From the host environment to a job

The [GitHub context](../src/Runner.Rattle/github_protocol/github_seed/README.md)
starts with a token and, when present, the nonempty system job name.
GitHub's rows then replace or extend that dictionary. A replacement
keeps the original position and key spelling. The masker receives a
representation of the initial token before this overlay.

After writing the workspace, the worker reads
[`server_url`](../src/Runner.Rattle/github_protocol/enterprise_gate/README.md).
A missing key or an empty string can trigger Enterprise fallback. A
nonempty string, even whitespace, keeps the supplied values. A null
receiver fails during the read. For a configured Enterprise runner
that needs fallback, the worker replaces the
[server, API and GraphQL URLs together](../src/Runner.Rattle/github_protocol/enterprise_urls/README.md).
The [composition proof](../src/Runner.Rattle/github_protocol/github_setup/README.md)
links the field order and fallback decision to the production code.
It checks the exact output strings for normalized HTTP and HTTPS
authorities. An explicit port disappears only for the matching
scheme's default. Job environment evaluation sees the result.

The [job context](../src/Runner.Rattle/github_protocol/job_dictionary/README.md)
starts as an ordered copy of the ordinary dictionary supplied by GitHub.
Setup can still see an incoming `job.status`. The worker first
[writes the job status](../src/Runner.Rattle/github_protocol/job_status/README.md)
when StepsRunner begins. For example, an unset job result writes
`success` without assigning that result. A failed step updates the
job. A canceled step by itself leaves it alone. The job cancellation
callback and the background step drain have separate update rules.

The worker installs a new [runner context](../src/Runner.Rattle/github_protocol/runner_fields/README.md)
after loading job data. On Linux x64 the required entries include
`os`, `arch` and `name`. The optional `debug` entry comes first when
enabled. A present `system.runnerEnvironment` adds `environment` even
when the string is empty. Tool cache, temporary directory and pipeline
workspace follow in that order on successful job setup.

The [tool-cache lookup](../src/Runner.Rattle/github_protocol/tool_search/README.md)
uses the first defined value among `RUNNER_TOOL_CACHE`,
`RUNNER_TOOLSDIRECTORY`, `AGENT_TOOLSDIRECTORY` and `agent.ToolsDirectory`.
An empty first value selects the default `_tool` directory and ends
the search. The [path export](../src/Runner.Rattle/github_protocol/tool_context/README.md)
preserves the original value for the expression and the host child
environment. A job container can translate the variable after export.

The queue starts before the [work-directory checks](../src/Runner.Rattle/github_protocol/work_access/README.md).
The pinned worker completes a job as failed if it cannot create or
validate that directory. Failure to create the tool directory occurs
outside the same catch. A [temporary-directory deletion](../src/Runner.Rattle/github_protocol/scratch_lifecycle/README.md)
can fail and still allow setup to continue. Failure to recreate that
directory escapes. The [setup proof](../src/Runner.Rattle/github_protocol/setup_storage/README.md)
distinguishes these cases from an old plan that finishes locally
without a worker completion event.

The Linux replacement uses private scratch directories and checks the
safety of tool paths separately. The context proofs cover field order
and selection. Whether a particular path exists and whether deletion
or creation succeeds are observations at runtime.

### Workspace preparation and service readiness

The worker [saves its tracking record](../src/Runner.Rattle/github_protocol/workspace_tracking/README.md)
and then applies the [cleanup option](../src/Runner.Rattle/github_protocol/workspace_cleanup/README.md).
For a fresh `owner/project` job under `/work`, the runner workspace is
`/work/project` and the GitHub workspace is `/work/project/project`.
An `outputs` cleanup can fail while enumerating a missing directory, even
after a successful tracking write. Later, a built-in checkout plugin can
[relocate the repository](../src/Runner.Rattle/github_protocol/checkout_move/README.md). A successful
workspace command changes `github.workspace` before saving the new path.

The [production cleanup rules](../src/Runner.Rattle/github_protocol/workspace_policy/README.md)
compare each direct directory with the full tracked paths. Tracking
`project/sub/child` alone does not protect `project/sub` during an
outputs sweep. The replacement also validates the stored path segments
and opens the configured workspace before this sweep. The original can
remove other untracked outputs even when the workspace is missing.

On the direct Docker path the worker checks the Linux [cgroup rows](../src/Runner.Rattle/github_protocol/docker_cgroup/README.md)
before it runs the [version commands](../src/Runner.Rattle/github_protocol/docker_probe/README.md).
The server command must supply a nonempty stdout line. Both commands
must succeed. The pinned code parses the server line twice, so an empty
client line is harmless. The [version parser](../src/Runner.Rattle/github_protocol/docker_version/README.md)
uses the first matching version, checks the optional patch for overflow
and compares major and minor to 1.35. For example, `1.34 or 2.0` fails
the minimum. This proof assumes ASCII digits in Docker output.

The [port declaration dictionary](../src/Runner.Rattle/github_protocol/docker_bindings/README.md)
keeps the first position of each exact string. For example, `80/tcp`,
`53`, `80/tcp`, `80/TCP` produce three entries in that order after
removing the repeat. A hook receives the original strings. Direct Docker
adds `-p ` to each. The [Linux port check](../src/Runner.Rattle/github_protocol/docker_port_policy/README.md)
also rejects empty strings and NUL, CR or LF before publishing the list.
This happens before Docker assigns any host ports.

For direct Docker, the [command order](../src/Runner.Rattle/github_protocol/docker_layout/README.md)
depends on whether the worker creates a job or service container or runs
a step action. The models keep [generated names](../src/Runner.Rattle/github_protocol/docker_names/README.md),
[environment flags](../src/Runner.Rattle/github_protocol/docker_flags/README.md)
and [mount quoting](../src/Runner.Rattle/github_protocol/docker_volume/README.md)
separate. A successful create selects the first nonempty
[stdout line](../src/Runner.Rattle/github_protocol/docker_output/README.md),
even when diagnostics arrive first on stderr.

The upstream [instance label](../src/Runner.Rattle/github_protocol/docker_ownership/README.md)
selects containers and networks for cleanup. The proof takes digest
bytes as input and ends at the arguments passed to the Docker client.

[Container conversion](../src/Runner.Rattle/github_protocol/container_template/README.md) evaluates the
whole service map before registering its members. An empty service image
produces a message and leaves the remaining services in order. The direct
Docker path registers cleanup before starting the job container and then
the services. Each service publishes its [port dictionary](../src/Runner.Rattle/github_protocol/container_context/README.md)
during startup. TCP and UDP share the same text key for a given container
port, so the last matching line determines its host port. The
[production parser](../src/Runner.Rattle/github_protocol/service_policy/README.md)
assumes ASCII numbers and protocol words. The source matcher also accepts
other UTF-16 decimal and word categories.

Only services enter the [health checks](../src/Runner.Rattle/github_protocol/service_health/README.md).
An empty initial inspection means ready. After `starting`, an empty status
counts as a failure. A completed sweep reports the failed services in
order. An interrupted sweep does not enter that reporting loop. The
[cleanup proof](../src/Runner.Rattle/github_protocol/container_cleanup/README.md) distinguishes a
reported failure from a service still eligible for log collection.
The production timer maps every sample to the original range and caps
the delay at 32 seconds. These contracts use observed filesystem and
Docker outcomes. They leave actual I/O, hook implementation and live
scheduling to integration tests.

### What a workflow sees in job.container and job.services

The worker [opens these dictionaries on demand](../src/Runner.Rattle/github_protocol/job_projection/README.md).
An existing ordinary dictionary retains unrelated keys, including service
aliases that this job never updates. A replaced key stays in its original
position with its original spelling. On first access a missing, malformed
or case-sensitive child becomes an empty ordinary dictionary.

Direct Docker writes the network first, including during services-only
setup. A job container gets its ID after inspection. A prepare-job hook
writes an ID before a network when both are present. Either route assigns
each [service object](../src/Runner.Rattle/github_protocol/service_object/README.md)
as a whole, with members in the order `id`, `ports`, `network`.
That ordering is visible to `toJSON(job)`.

Only [prepare-job replies](../src/Runner.Rattle/github_protocol/hook_members/README.md)
decode the context and Alpine flag. A script or container step can save
state while ignoring these extra fields. Cleanup still decodes the state
object and discards the replacement. If a preparation error follows a
state change, the new state remains available for cleanup.

### Selecting a container and passing its environment

The [manager selection](../src/Runner.Rattle/github_protocol/hook_switch/README.md)
happens in two stages at the pin. The path alone decides which manager
is created. A later check requires a true job flag as well as a nonempty
path. When only the path is set, the selected branch can lack a manager.
At the review baseline, the [Linux worker](https://github.com/javaDevJT/runner/blob/892b2c978dcd2c6d47f510255e0ad94ea1356ee0/src/Runner.Rattle/src/worker.rt#L1746-L1753)
compares the string flag to `true` without trimming it. With that flag
enabled, [path validation](https://github.com/javaDevJT/runner/blob/892b2c978dcd2c6d47f510255e0ad94ea1356ee0/src/Runner.Rattle/src/container_hooks.rt#L73-L80)
treats a missing variable as direct execution and an empty value as an
error. Test both cases and a whitespace-padded flag when changing setup.

The [production selectors](../src/Runner.Rattle/github_protocol/container_projection/README.md)
must reproduce the source decisions for the exact `docker://` prefix,
service command permissions, required job images and skipped services.
The caller still has to report the skipped service by alias.

The [registry proof](../src/Runner.Rattle/github_protocol/registry_image/README.md)
compares both names derived from each image. The port uses a distinct
default key for Docker Hub and recognizes `localhost/image` as local.
Neither choice expands the set of names eligible for the GitHub token.
The source gives [login and pull](../src/Runner.Rattle/github_protocol/registry_pull/README.md)
three calls each. A thrown pull and a returned failure have different
effects on registry cleanup.

For a job container, [mount order](../src/Runner.Rattle/github_protocol/job_mounts/README.md)
and the order used for path translation differ. Work can match before
a more specific tools path. The [Linux lookup](../src/Runner.Rattle/github_protocol/job_alias/README.md)
checks workflow and home first. It then maps the private temporary
root to `/__w/_temp` before considering work, tools and externals.
The local bind list is narrower than the reference and omits the
Docker socket. A separate [admission check](../src/Runner.Rattle/github_protocol/job_volume/README.md)
rejects user destinations that can hide or be hidden by system mounts.

A [step path](../src/Runner.Rattle/github_protocol/job_step_paths/README.md)
such as a working directory loses surrounding double quotes inside
a job container. A nonempty volume source prefix permits the C#
table lookup, which needs an exact path or slash descendant to
replace the root. A user bind alone does not create a new alias.
Direct Docker and container hooks both translate environment values
without stripping quotes. The runner administrator's job script runs
on the host even when final file processing sees a job container.

The original also fills missing
[proxy keys](../src/Runner.Rattle/github_protocol/job_proxy/README.md) separately for
uppercase and lowercase spellings. An explicitly empty value blocks that
default but can still produce a [key-only option](../src/Runner.Rattle/github_protocol/docker_option/README.md)
on the command line. The port's job environment file instead writes an
explicit empty value.

### What runs before the first action

The [job hook policy](../src/Runner.Rattle/github_protocol/hook_schedule/README.md)
checks action preparation before admitting either configured hook.
The proofs also distinguish a later setup failure from cancellation
after the job reaches its steps. A reached hook has an `always()`
condition. Runner shutdown skips that evaluation.

Both a reached hook and a prepared action can
[write the GitHub event](../src/Runner.Rattle/github_protocol/event_encoding/README.md).
The worker's format selector distinguishes a missing event from an
explicit null. It preserves raw string data, including an empty
string. Other values use indented JSON supplied by the serializer.
The file write must succeed before publishing `event_path`.

A pre-step may change that file before the main handler runs. The
[invocation history](../src/Runner.Rattle/github_protocol/event_replay/README.md)
records a fresh write at each reached stage, including when the payload
identity is unchanged. Its proof allows arbitrary edits between pre and
main. It leaves the file contents unknown after a failed write.

The [initialization proof](../src/Runner.Rattle/github_protocol/job_admission/README.md)
separates preparing actions from executing the steps built during
preparation. Failure while resolving actions can prevent even the
operator's job-start hook from running. On a successful return, an
OIDC job may still wait for its first job-record update or a one-second
timeout before the runner enqueues any steps.

The [forward queue](../src/Runner.Rattle/github_protocol/job_setup/README.md)
puts the optional start hook before image pulls and builds, container
startup and tracked pre-actions. The worker appends main actions and
explicit background controls in declaration order. A required implicit
wait is last. The completed hook and snapshot request use the separate
post stack.

### How the worker finds an action and its tools

With action batching enabled, the pinned runner first gathers the
[children of sibling composites](../src/Runner.Rattle/github_protocol/action_batch/README.md)
in order. Two paths in the same repository at the same revision share a
key, so the first child determines which path is sent. The runner does
one [preview](../src/Runner.Rattle/github_protocol/action_lookahead/README.md)
for the combined list before preparing the individual groups. A child
missing from the reply can be requested again in its group. A missing
entry after that lookup fails preparation before the watermark check.

At the review baseline the Linux worker collects [job steps](https://github.com/javaDevJT/runner/blob/892b2c978dcd2c6d47f510255e0ad94ea1356ee0/src/Runner.Rattle/src/worker.rt#L1775-L1779)
and later prepares the [children of one composite](https://github.com/javaDevJT/runner/blob/892b2c978dcd2c6d47f510255e0ad94ea1356ee0/src/Runner.Rattle/src/worker.rt#L1201-L1228)
at a time. Identical download keys can still produce a different series of
GitHub requests. To check batching, put two paths from one revision in
different sibling composites and inspect the first path and request count.

The [manifest reader](../src/Runner.Rattle/github_protocol/input_fields/README.md)
selects the default expression schema for the literal key `default`.
With `Default`, the reader can retain a Boolean or number, and the
converter still recognizes the input default. For `default` the
[permitted roots](../src/Runner.Rattle/github_protocol/input_scope/README.md)
are `github`, `strategy`, `matrix`, `job` and `runner`. The extension
function `hashFiles` accepts one to 255 arguments.

The [two input warning checks](../src/Runner.Rattle/github_protocol/input_warning_policy/README.md)
use different comparisons. If `path` is deprecated, supplying `PATH`
still satisfies the declaration but misses the exact message lookup.
An exact match emits its warning before defaults run. A failed default
prevents the later aggregate warning for unexpected repository inputs.
Container actions recognize `entryPoint` and `args` even without declarations.

The [output definition](../src/Runner.Rattle/github_protocol/output_keys/README.md)
accepts `description` and `value` in either order. An empty mapping or
a description alone is valid. Only a composite action evaluates the
mapping for publication. A [value expression](../src/Runner.Rattle/github_protocol/metadata_scope/README.md)
may read `steps`. That permission does not apply to the description.
The reader checks named roots even in branches evaluation can skip.

For a composite manifest the [pipeline converter](../src/Runner.Rattle/github_protocol/uses_reference/README.md)
interprets a decoded `uses` string. The comparison parser does not decide
which action runs. A lower-case `docker://` starts an image reference.
The forms `./` and `.\` preserve the entire local path, including `@`.
The `$/` form strips the prefix and extra leading slashes, then rejects
any `@`. The self-repository feature controls resolution later.

The [external repository parser](../src/Runner.Rattle/github_protocol/uses_repository/README.md)
requires exactly one `@` followed by a nonempty ref. It drops empty
components on either kind of slash before the separator. For example,
`o//r\sub@refs/heads/main` gives repository `o/r`, directory `sub` and
ref `refs/heads/main`. The [validation proof](../src/Runner.Rattle/github_protocol/uses_split/README.md)
relates a component count to successful field extraction for arbitrary
byte lists. The [worker decisions](../src/Runner.Rattle/github_protocol/uses_policy/README.md)
also check prefix selection and repository resolution. The local worker
rejects an empty registry image during conversion. The pinned worker
rejects it during preparation.

The worker skips advance preparation for workspace actions. At load time
it looks under the workspace or the downloaded repository directory.
The [file selector](../src/Runner.Rattle/github_protocol/action_files/README.md)
prefers `action.yml`, then `action.yaml`, then `Dockerfile`, then
`dockerfile`. A bad manifest stops the load even if a Dockerfile exists.
The pinned loader checks `action.yml` again before opening a manifest.
The production proof assumes files remain present or absent between probes.

For container actions a [cached image](../src/Runner.Rattle/github_protocol/action_image/README.md)
can replace either the declared image or the path of a standalone Dockerfile
after the file lookup succeeds. An image named `docker://a/Dockerfile`
still refers to a registry. An image named `dir/Dockerfile.dev` selects
a build and preserves the filename's spelling.

The [preparation pass](../src/Runner.Rattle/github_protocol/action_setup/README.md)
collects registry pulls by image and builds by repository, action path
and ref. Within a [group](../src/Runner.Rattle/github_protocol/image_groups/README.md)
the first spelling wins for a pull. The last build record supplies the
recipe and working directory for all its step IDs. Without container
hooks the runner schedules pulls before builds. A returned nonzero
[Docker result](../src/Runner.Rattle/github_protocol/action_build/README.md)
allows two retries during preparation. A Dockerfile built later by the
action handler gets one attempt.

When a [composite reloads](../src/Runner.Rattle/github_protocol/embedded_load/README.md),
the worker restores saved child IDs by position. The first child beyond
the cached list fails the load. A shorter list can reuse the prefix.
Fresh `$/` references require a second resolution pass, including the
pre and post lists. Each missing parent field falls back independently
to the corresponding workflow value.

The [PATH history](../src/Runner.Rattle/github_protocol/path_history/README.md)
keeps the latest spelling of each culture-equivalent entry. Handlers
read the entries newest first. With additions present, a host step's
[PATH](../src/Runner.Rattle/github_protocol/path_prefix/README.md) uses
the first non-null job variable, task environment value or process PATH.
An empty value can win. Shell lookup uses the process PATH directly.
With prefix `A` and existing value `A:B`, host execution keeps `A:B`.
Direct Docker execution supplies `A:A:B`. Container hooks receive the
reversed list separately. The [production PATH proof](../src/Runner.Rattle/github_protocol/path_policy/README.md)
checks the source and delimiter decisions for host, shell lookup and
container paths. It relates the byte after the prefix to the complete
colon-terminated comparison for prefixes and base strings of any length.

### Selecting the shell and the working directory

A job can send several [defaults mappings](../src/Runner.Rattle/github_protocol/run_defaults/README.md).
In each mapping the worker selects the first `run` entry ignoring case.
It replaces all previous run defaults. If a later mapping sets only
`shell`, the previous `working-directory` disappears. A layer without
`run` leaves both settings alone.

[Step settings](../src/Runner.Rattle/github_protocol/script_policy/README.md)
are resolved after this replacement. For an ordinary top-level step
with both job defaults present, the following cases matter.

| Step input | Shell | Working directory |
| --- | --- | --- |
| Key omitted | Job default | Job default |
| Empty string | Job default | Workspace |
| String with one space | Supplied shell option | Supplied directory |

Embedded composite steps cannot inherit these job defaults. An
implicit Linux shell records `sh`, including when the host found bash.
For an explicit shell, the [option parser](../src/Runner.Rattle/github_protocol/script_parse/README.md)
splits at the first literal space and trims only the start of the tail.
The [argument format and suffix](../src/Runner.Rattle/github_protocol/script_templates/README.md)
accept built-in names ignoring case. The [script contents](../src/Runner.Rattle/github_protocol/script_text/README.md)
use an exact, case-sensitive switch. A command spelled `PWSH` can
receive a `.ps1` suffix without the lowercase PowerShell wrapper.

The Linux [search path](../src/Runner.Rattle/github_protocol/which_path/README.md)
combines the prepend history with the process PATH. A fully qualified
existing file [wins immediately](../src/Runner.Rattle/github_protocol/which_lookup/README.md).
The [display pass](../src/Runner.Rattle/github_protocol/script_search/README.md)
skips host validation for containers. During execution the implicit
shell tries bash first and requires sh on a miss. An explicit container
command can still run when optional host lookup finds nothing.
The [format check](../src/Runner.Rattle/github_protocol/script_format/README.md)
looks for a literal `{0}`, then the caller resolves the script path and
escapes double quotes before passing the path to the formatter.

The proof separates the four shipping decisions about selecting
defaults and naming the command from the rest of the C# handler.
For example, the [native shell adapter](../src/Runner.Rattle/src/shell.rt)
resolves relative paths against the workspace and supports python3
as a convenience. The reference dictionary has no python3 entry.
A proof about that dictionary does not establish executable discovery
or argument parsing on an actual host.

### How steps publish values and actions consume them

The [expression lookup](../src/Runner.Rattle/github_protocol/expression_dictionary/README.md) follows the
chosen dictionary through `case`, `&&` and `||`. Linux `env` keeps `A` and
`a` distinct. The production predicate covers that comparison and ASCII
case folding for ordinary keys. Its companion `context_comparer` must
agree with the compact decoder on every byte tag, including type 2 for
ordinary dictionaries and type 5 for case-sensitive ones. The caller
must preserve that choice through nested selections.

The worker [merges command errors](../src/Runner.Rattle/github_protocol/continue_policy/README.md)
before evaluating a supplied `continue-on-error` on failure. If the rule
evaluates to true, the original outcome stays failed while the conclusion
becomes successful. A bad rule cannot turn a successful execution into
a failed step at this point because the evaluator is never called.

Two properties of the runner's dictionaries matter here. Replacing an
entry preserves its original spelling and position. The comparer can
change as a value moves between dictionaries.

* [Step publication](../src/Runner.Rattle/github_protocol/step_publication/README.md)
  places outputs before outcome and conclusion. An ordinary output write
  to a generated step name is suppressed. A deferred flush can publish
  just the outputs for that name. Writing `A=1`, `a=2`, `A=3` gives
  `A=3` in the ordinary step dictionary. The case-sensitive background
  buffer instead holds `A=3`, `a=2` in that order. Flushing those entries
  leaves `A=2` in the case-insensitive dictionary.
* [Environment publication](../src/Runner.Rattle/github_protocol/environment_buffer/README.md)
  uses the comparers in the opposite order. On Linux the same sequence
  sets `A=3` and `a=2` for an immediate write. A background step keeps
  one pending entry, `A=3`. A flush updates only that exact spelling.
  Both input routes reject `NODE_OPTIONS`. The [command proofs](../src/Runner.Rattle/github_protocol/environment_command/README.md)
  also distinguish a blocked pair from a command exception and a later
  exception while flushing a malformed key.
* [Input resolution](../src/Runner.Rattle/github_protocol/action_inputs/README.md)
  preserves supplied values, including empty strings. Only declared inputs
  missing from `with` use defaults. A supplied `foo bar` followed by a
  defaulted `foo_bar` writes the same Linux variable twice. The default
  wins that [environment export](../src/Runner.Rattle/github_protocol/input_environment/README.md).
  For Docker, [omitted and empty arguments](../src/Runner.Rattle/github_protocol/input_policy/README.md)
  have different fallback behavior.
* A job container can rewrite paths in the cloned `github` and `runner`
  contexts. The [path walk](../src/Runner.Rattle/github_protocol/input_paths/README.md)
  protects the exact key `host-workspace` at every depth. The
  [production decisions](../src/Runner.Rattle/github_protocol/template_paths/README.md)
  also publish the original checkout on a host step with the feature
  enabled. When disabled, an existing host key still takes precedence
  for `hashFiles`. Each embedded
  child starts with [current global values](../src/Runner.Rattle/github_protocol/composite_environment/README.md)
  and then inherits only explicit parent environment overrides.
* In an embedded main step, `success()` and `cancelled()` can both be true
  when cancellation precedes callback registration. The
  [cancellation proof](../src/Runner.Rattle/github_protocol/composite_cancellation/README.md)
  tracks the composite and job statuses separately. A later callback
  updates both before retesting.
* When the job flag or process switch enables composite markers, the
  parent records the [qualified ID](../src/Runner.Rattle/github_protocol/marker_wire/README.md)
  and [display name](../src/Runner.Rattle/github_protocol/marker_display/README.md)
  before starting the timer. The display limit is 1,000 UTF-16 units
  before [property escaping](../src/Runner.Rattle/github_protocol/marker_property/README.md).
  The [worker limit](../src/Runner.Rattle/github_protocol/marker_limits/README.md)
  can split a surrogate pair. In [generated step IDs](../src/Runner.Rattle/github_protocol/context_segment/README.md),
  the two units of that pair become two underscores.
  A [continued failure](../src/Runner.Rattle/github_protocol/marker_result/README.md)
  can have `outcome=failure` and `conclusion=success`. A skipped child
  reports zero milliseconds. A condition evaluation error reports two
  failure fields and the actual elapsed time.
* The converter [reserves explicit IDs](../src/Runner.Rattle/github_protocol/context_ids/README.md)
  across the sequence first. If a later child has ID `__RUN`, an earlier
  unnamed script can receive `__run_2`. The proofs cover the
  [source of the name](../src/Runner.Rattle/github_protocol/context_source/README.md),
  the [100-character limit with suffix](../src/Runner.Rattle/github_protocol/context_candidate/README.md)
  and the [first free candidate](../src/Runner.Rattle/github_protocol/context_search/README.md)
  through attempt 999. The generated-name limit does not apply to
  explicit IDs. At the pin, the explicit syntax check also bypasses a
  malformed spelling of 100 UTF-16 units or more. This statement is
  about the worker converter after schema validation.
* [Composite outputs](../src/Runner.Rattle/github_protocol/composite_outputs/README.md)
  are evaluated as a mapping before any setter runs. A setter failure
  leaves earlier writes in place. The [cleanup stack](../src/Runner.Rattle/github_protocol/composite_post/README.md)
  visits registered candidates in reverse push order. The first actual
  registration supplies the condition.

These proofs take the observed event order, comparison identities, parsed
values and expression results as inputs. They check how the runner should
use those observations. Correct observation and dispatch in the full
worker remain separate obligations.

### How the worker reads context values

The [accessor inventory](../src/Runner.Rattle/github_protocol/context_calls.tsv)
records each call, definition and interface declaration for the worker
and plugin context methods. The [guard](../src/Runner.Rattle/github_protocol/context_calls.py)
checks the operation, first operand, role and source span against the
pin. Each span must fall inside a named proof's source anchors. The
scanner keeps interpolated expressions, including the job label inside
the debugger message. New accessor names, method groups and computed
getter keys require review. It scans textual mentions in Runner C#
files. Direct dictionary indexing and arbitrary C# data flow lie
outside this inventory.

The [working directory rules](../src/Runner.Rattle/github_protocol/context_directory/README.md)
separate Node's work directory fallback, the Git probes' directory
checks and the Docker build overload's null-only fallback. A supplied
empty build directory suppresses the workspace read.
The [job environment rules](../src/Runner.Rattle/github_protocol/job_environment/README.md)
cover the ordinal Linux comparer and the global assignment that occurs
before the expression setter validates each evaluated key.

The [worker accessors](../src/Runner.Rattle/github_protocol/context_access/README.md)
distinguish missing keys, empty strings, failed lookups and values that
need JSON conversion. Linux environment keys keep their case. The
[setup decisions](../src/Runner.Rattle/github_protocol/context_setup/README.md)
separate the repository checks before and during directory preparation.
An empty repository can pass the first check and fail the second.

Setup can already have written lines when a later assertion fails.
The [version and identity requests](../src/Runner.Rattle/github_protocol/setup_banner/README.md)
depend on the credential read and presence of a client ID key. The
[permissions group](../src/Runner.Rattle/github_protocol/setup_groups/README.md)
opens before parsing. A parse exception can leave it open and still
permit the source, cache, [proxy and action lock notices](../src/Runner.Rattle/github_protocol/setup_details/README.md).
The [workflow reference](../src/Runner.Rattle/github_protocol/workflow_display/README.md)
needs a supplied SHA to show a ref. The presence of the path key also
triggers the input check. A missing context, a supplied null input
dictionary or an exact dictionary can abort setup after the Uses line.
The line models describe pre-mask requests. The [worker check](../src/Runner.Rattle/github_protocol/workflow_admission/README.md)
can validate those inputs without publishing the workflow path, values
or parser details.

The [disk monitor](../src/Runner.Rattle/github_protocol/disk_warning/README.md)
can post a warning from the setup context while later work runs. Its
proof separates an absent threshold from a disabled monitor and shows
when a below-threshold observation ends the warning loop.

The [artifact plugins](../src/Runner.Rattle/github_protocol/artifact_path/README.md)
request the workspace even when given an absolute path. A failed getter
stops the request. A successful lookup with no value still permits an
absolute target. File access and path normalization are separate effects.

### Which GitHub fields an action can see

The [ordered step model](../src/Runner.Rattle/github_protocol/action_history/README.md)
distinguishes the action name from the repository and ref. An action's
step environment and condition see the new name with the previous shared
pair. A skipped action leaves that pair in place. A background action
gets its own GitHub context after the condition, so its repository and
ref cannot replace the pair seen by the next top-level action.

After loading the action and registering any post step, the worker
[writes the event file](../src/Runner.Rattle/github_protocol/webhook_payload/README.md)
for each invocation that reaches the writer. A missing event leaves the
path untouched. A present empty string writes an empty file. The worker
publishes the path after the write succeeds. Job hooks also call this
writer after checking the hook script.

Before evaluating action inputs, the worker installs
[the repository and ref](../src/Runner.Rattle/github_protocol/action_identity/README.md).
It clears both strings for scripts, images and local actions. A repository
action uses the resolved name without a subdirectory and the action ref.
The proofs assume decoded fields, the observed serialization and file
outcomes, and a completed pair of context assignments.

### Service access inside an action

The upstream reader first interprets a plain YAML scalar as a possible
null, Boolean or [number](../src/Runner.Rattle/github_protocol/yaml_numbers/README.md).
An action field whose schema requires a string can still accept a typed
value. The reader converts that value to text before checking whether
it is empty. The [literal contracts](../src/Runner.Rattle/github_protocol/yaml_values/README.md)
distinguish both readers' explicit string tags and take the host's numeric
conversion and formatting as inputs.

The [regression cases](../src/Runner.Rattle/github_protocol/manifest_scalars/README.md)
record two earlier Linux decisions. The field guard rejected a plain
`runs.main: 1+2` as numeric, while the original accepts the string `1+2`.
The Linux reader preserved the digits in `default: 1.00`. The original
uses `1` after numeric formatting. These cases distinguish identifying
a possible scalar from resolving and rendering it.

The manifest readers accept `node12`, `node16`, `node20` and `node24`
ignoring ASCII case. HandlerFactory selects Node 24 for all four. The
step host then chooses the standard or Alpine executable.

Both Node and container handlers can receive the runtime URL and job
token. A nonempty `PipelinesServiceUrl` can override only the URL.
Scripts also receive the identity request URL and token when the same
connection advertises `GenerateIdTokenUrl`. The Node-only cache v2
switch and orchestration switch use the worker variable Boolean parser,
which excludes `1` and `$true`. An explicit services mapping suppresses
legacy sidecar resolution, including when that mapping is empty.

### What reaches a built-in plugin

The [worker](../src/Runner.Rattle/github_protocol/plugin_catalog/README.md)
recognizes four plugin keys and allows five assembly-qualified names at
launch. Only checkout v1.1 has a cleanup class. The worker sends one
[serialized context](../src/Runner.Rattle/github_protocol/plugin_context/README.md)
to the host on stdin. It includes all expression values and global
variables with their secret flags. A field such as `github.token` can
therefore reach the plugin even though the environment allowlist excludes
it. Keep the context out of diagnostics.

The [host](../src/Runner.Rattle/github_protocol/plugin_host/README.md)
reads the context and sets any supplied culture before loading the plugin.
Startup errors go to stderr. Errors inside the activation and invocation
block use plugin error and debug output and return status 1. If error
reporting throws, the outer handler also writes an exception to stderr.
The internal checkout command is enabled for the invocation on both output
streams and removed in a finally block.

The [plugin connection](../src/Runner.Rattle/github_protocol/plugin_service/README.md)
uses the first system endpoint. It never searches later rows for a better
credential. The ordinary job runner requires a unique match. The
[input and context getters](../src/Runner.Rattle/github_protocol/plugin_values/README.md)
also distinguish an absent key from a present value of the wrong type.
An empty string is a third case.

[Debug output](../src/Runner.Rattle/github_protocol/plugin_debug/README.md)
preserves trailing empty lines. The
[legacy encoder](../src/Runner.Rattle/github_protocol/plugin_wire/README.md)
leaves percent signs unchanged. A literal `%0A` and a line feed can
produce identical bytes. These contracts describe the pinned plugin
protocol. They do not establish that the Linux package ships a .NET host.

### How the built-in checkout plugins use Git

The [two repository plugins](../src/Runner.Rattle/github_protocol/checkout/README.md)
run in the original runner's plugin host. Their behavior is separate from
the JavaScript shipped by later versions of `actions/checkout`.

Start with [the requested ref](../src/Runner.Rattle/github_protocol/checkout_inputs/README.md).
For an explicit ref without a version, [commit recognition](../src/Runner.Rattle/github_protocol/checkout_hash/README.md)
looks for a 40- or 64-digit hexadecimal word anywhere in the ref. For
pull requests the [prefix check and replacement](../src/Runner.Rattle/github_protocol/checkout_pull/README.md)
use different case rules. The [fetch and checkout targets](../src/Runner.Rattle/github_protocol/checkout_refs/README.md)
preserve that difference. The [remote](../src/Runner.Rattle/github_protocol/checkout_remote/README.md)
comes from the workflow server authority in v1.0 and from GitHub.com in v1.1.

The [Git command manager](../src/Runner.Rattle/github_protocol/checkout_invoker/README.md)
accepts Git 2.0, but the source provider requires 2.9. The
[child environment](../src/Runner.Rattle/github_protocol/checkout_environment/README.md)
can include secret variables. Treat it and the
[command arguments](../src/Runner.Rattle/github_protocol/checkout_cli/README.md)
as sensitive. The [header contracts](../src/Runner.Rattle/github_protocol/checkout_headers/README.md)
cover masking and the choice of Git setting. Version 1.1 persists the
GitHub setting before fetching. Its LFS fetch gets no extra authorization
argument. A failure can leave a written setting without the
[post-action state](../src/Runner.Rattle/github_protocol/checkout_state/README.md)
needed to remove it. The model distinguishes those outcomes and does
not assume Git, the filesystem or another process performed cleanup.

Both [source providers](../src/Runner.Rattle/github_protocol/checkout_prepare/README.md)
require exactly one system connection even with an explicit token.
They try to reuse a matching repository and fall back to deleting it if
a requested cleanup command fails. The [local Git rules](../src/Runner.Rattle/github_protocol/checkout_local/README.md)
preserve the literal backslashes in the lock filenames on Linux.

The [failure order](../src/Runner.Rattle/github_protocol/checkout_progress/README.md)
distinguishes command errors from the cancellation checks between commands.
A returned LFS failure requests the last LFS log at any depth.
The [checkout matcher](../src/Runner.Rattle/github_protocol/checkout_matcher/README.md)
recognizes `fatal: ` in both versions. Version 1.1 also recognizes `error: `
and selects capture group two. Both providers remove the matcher by owner
even when an operation throws after installation.

### From action output to a published step

Step labels and log text have different paths to GitHub. The
[step name proof](../src/Runner.Rattle/github_protocol/step_names/src/lib.rt) checks
the precedence of legacy strings, tokens and generated labels. A
successful later evaluation can trigger a masked timeline name update
before evaluating the condition.

1. A command line can change workflow state, add an issue or register
   a mask. The command registry, paused state and echo policy matter
   before any handler sees its value.
2. At step exit, file commands can contribute more outputs, state or
   errors. An exception propagating from a file handler makes the command
   fail. An error issue alone does not set that result. The command
   result merges before the continue-on-error decision.
3. An issue can be logged after the per-severity record limit is reached.
   Embedded steps collect issues separately. The log, parent log and
   queue receive the same masked message before the console size and
   depth limits apply. This guarantee concerns the selected message,
   leaving other annotation fields and secret discovery outside it.
4. The summary handler checks the input byte size, masks each text line
   and writes a Linux newline. Legacy attachment and Results metadata
   use distinct delivery paths. An embedded summary uses its own step
   ID. Use the scrubbed byte count for the Results size check.

### Job output validation and completion

The [output proof](../src/Runner.Rattle/github_protocol/output_map/README.md)
checks every expanded key before filtering any values. For example,
`Build` and `build` in the same mapping fail evaluation even if the second
value is empty or would be masked. A bad key leaves the output dictionary
empty. A later exception while processing an individual value preserves
the prefix already written. The worker still evaluates the environment
URL separately.

For a normal Run Service completion, an empty output dictionary travels as
`outputs: {}`. The legacy worker event includes it from plan version eight.
A forced listener event omits it. The [name comparison proof](../src/Runner.Rattle/github_protocol/wire_names/README.md)
compares ASCII names directly and relies on the host's comparison for
general Unicode input.

### Shutdown before completion

When the worker owns a queue, [shutdown](../src/Runner.Rattle/github_protocol/queue_shutdown/README.md)
signals and joins the consumers before draining the console, Actions
files, Results files and timelines. It then disposes the job client
and the Results client. An escaping error can prevent later stages.
The wrapper clears its queue reference even on failure.

The [completion packet](../src/Runner.Rattle/github_protocol/queue_completion/README.md)
then depends on the channel. A failed shutdown drops the queue's
telemetry. Run Service retains the result. A legacy job merges failure
and retains its old plan-version gate for sending a worker event.
The listener owns the finish request on an older legacy plan.

The [outer loops](../src/Runner.Rattle/github_protocol/queue_retry/README.md)
distinguish an exception that ends the operation immediately from
a generic failure. After five generic failures the worker or listener
has waited five times for five seconds each. The last wait precedes
the aggregate exception. It never authorizes a sixth send. Inner
SDK retries are separate. The [completion proof](../src/Runner.Rattle/github_protocol/completion_control/README.md)
compares the production delay and send budget with each source loop.
The final wait is independent of the resend decision. Shutdown can
suppress the wait in the Linux adapter.

On both legacy routes, the [error envelope](../src/Runner.Rattle/github_protocol/completion_envelope/README.md)
has to yield a [typed exception](../src/Runner.Rattle/github_protocol/completion_types/README.md)
from the caller's catch list. The source has two declarations for
the same legacy plan-not-found name. The first encountered mapping
wins. Linux uses the same-name declaration. A direct reference to
the sibling class still reaches the generic failure path.

### From worker updates to GitHub

The [queue inventory](../src/Runner.Rattle/github_protocol/deliveries.tsv)
links the original worker calls to the functions that specify them.
It follows console messages, Actions attachments, Results uploads and
timeline records through the queue, including calls that reenter it.
For instance, a successful legacy log append queues a timeline update
to attach the log ID. Disabling Results in hybrid mode can queue a
warning on a separate telemetry record. Neither update is a new step.

Action preparation can contribute an infrastructure error to the report.
The [typed catches](../src/Runner.Rattle/github_protocol/preparation_issues/README.md)
distinguish resolution, transfer and invalid archives. For example, a
missing archive and an access denial both end retries, but only the
[missing archive](../src/Runner.Rattle/github_protocol/preparation_catches/README.md)
can trigger the download wrapper. A bad root count after extraction
also differs from a nonzero tar exit.

The [issue owner](../src/Runner.Rattle/github_protocol/preparation_owner/README.md)
determines which record has room for the error. Embedded issues go to
the job unless `RunService.FixEmbeddedIssues` forwards them to the
enclosing task. A job record must also allow job-level annotations.
Conversion needs a nonblank message. Among converted infrastructure
annotations, the [first nonempty category](../src/Runner.Rattle/github_protocol/issue_history/README.md)
survives later writes in the same publication order. A debugger tunnel
loss can set the field directly.

The [wire fields](../src/Runner.Rattle/github_protocol/infrastructure_fields/README.md)
separate an annotation flag, the category in normal Run Service completion
and the members of a legacy timeline issue. A dispatcher crash passes a
null category. A legacy plan event has no corresponding job-level field.
The [worker bindings](../src/Runner.Rattle/github_protocol/preparation_policy/README.md)
prove classification and retention against the source models, including
the owner and conversion gates in the composition.

Each owner has ten slots per severity. An issue uses a slot before
blank-message filtering, and [replayed issues](../src/Runner.Rattle/github_protocol/issue_replay/README.md)
follow the owner's direct issues. The [publication proof](../src/Runner.Rattle/github_protocol/issue_publication/README.md)
carries those counts across both lists and the category across owners.
For example, if a blank error uses the last error slot, a later error
cannot set the category. A warning with space in its own list still can.
The [destination proof](../src/Runner.Rattle/github_protocol/issue_policy/README.md)
connects the worker's two selectors to the task and job routes for
every count and flag combination. The
[pending collector proof](../src/Runner.Rattle/github_protocol/issue_capacity/README.md)
shows why the worker can hold just ten issues per severity before
replay. The owner can never have more room than that, so it receives
the same ordered prefix as it would from an unbounded collector.

[Log writes](../src/Runner.Rattle/github_protocol/issue_logging/README.md)
can continue after the issue list fills. On replay, the owner's order
can change the step number while the child's log line number survives.
The [message prefix](../src/Runner.Rattle/github_protocol/issue_prefix/README.md)
is measured after masking in UTF-16 units. The proof accounts for a
supplementary character that crosses the 4,096-unit boundary.

On [startup](../src/Runner.Rattle/github_protocol/queue_start/README.md),
client initialization precedes the check for consumers already
running. A fresh launch starts all four consumers. The [admission rules](../src/Runner.Rattle/github_protocol/queue_admission/README.md)
are specific to each queue. An inactive Results client can trigger a
file deletion at admission. If the client becomes inactive after the
file was accepted, the later handler leaves the source in place.

The [consumer schedule](../src/Runner.Rattle/github_protocol/dequeue_clock/README.md)
uses 250 ms for each of the first 240 ordinary console passes, even
when empty. Subsequent console passes wait 500 ms. In a normal
[file dequeue](../src/Runner.Rattle/github_protocol/dequeue_pass/README.md)
the limit is checked after insertion, so eleven files can leave
the queue. A signalled shutdown joins the running loops before the
final forced drains. A new sub-timeline can trigger another immediate
timeline pass.

The execution context also exposes [progress](../src/Runner.Rattle/github_protocol/timeline_progress/README.md)
and [detail records](../src/Runner.Rattle/github_protocol/timeline_detail/README.md).
At the pin neither method has a caller in the runner projects. Their
contracts cover the behavior if invoked. The [source check](../src/Runner.Rattle/github_protocol/delivery.py)
requires review of new calls and bare references to either method.
It checks named C# patterns, including interface declarations, consumers,
the throttling subscription and explicit client calls. A method group
that names one of the reviewed public operations also requires review.
The check cannot infer dynamic invocation or the order in which
concurrent workers see each other’s updates.

### What the original job timeline records for a skipped step

The original worker uses a [condition trace writer](../src/Runner.Rattle/github_protocol/trace_sink/README.md)
for an initial check and another for a cancellation retest. Only Info
enters the writer's buffer. Debug visibility is independent. The
[expression evaluator](../src/Runner.Rattle/github_protocol/trace_events/README.md)
can omit the expanded expression when it adds no information.

The [buffer proof](../src/Runner.Rattle/github_protocol/trace_buffer/README.md)
models each line as a ticket. A false top-level condition with no
evaluation error supplies the initial trace as the timeline result code.
An embedded skip and a cancellation retest do not supply that field.
When shutdown suppresses evaluation, the original worker can supply
an empty string. The [completion rule](../src/Runner.Rattle/github_protocol/trace_code/README.md)
preserves a previous code for a null argument and replaces it for an
empty string. The [timeline batch](../src/Runner.Rattle/github_protocol/trace_delivery/README.md)
then selects the latest defined value for the matching record.

These are observations of the pinned worker. They do not establish
that a trace is safe to disclose. The Linux replacement omits this
trace. The models use comparisons and opaque tickets for the result
code without copying diagnostic text into any service payload.

### Timeline retries and crash repair

The [queue](../src/Runner.Rattle/github_protocol/timeline_pass/README.md)
takes up to 26 fresh records per known timeline in a normal scan. Shutdown
removes that limit. A retry buffer joins a batch only when there are fresh
records for the same timeline. Earlier records come first.

The [merge proof](../src/Runner.Rattle/github_protocol/record_replay/README.md)
tracks which snapshot supplies a field for a given record ID. Splitting
the input into a buffered prefix and a fresh suffix gives the same answer
as processing it in one pass. For example, a later positive error count
can decrease the earlier count, while an empty issue list leaves the
earlier issues intact. Variables update independently by key.

If a shutdown scan creates a detail timeline, the queue scans again. A
failure on the main timeline can then leave buffered variables without
raising an error on an idle rescan. The [scan history](../src/Runner.Rattle/github_protocol/timeline_trace/README.md)
records both facts. The error list belongs to the current scan.

The listener has a separate path for an unexpected worker exit. On the
legacy service it can fetch the existing job record, append an error,
increment the count, set the result to failed and mark the record complete.
When [captured diagnostics](../src/Runner.Rattle/github_protocol/crash_capture/README.md)
contain the I/O exception marker, it can attempt a forced event even after
the [direct patch](../src/Runner.Rattle/github_protocol/crash_patch/README.md)
fails. The proof describes those attempts. It cannot establish that the
diagnostic text is safe to publish or that GitHub accepted the update.

The [source check](../src/Runner.Rattle/github_protocol/replay.py)
ties the 19 agent members and 33 timeline members to their C# declarations.
It checks the replacement, clone, merge and repair assignments and the
workflow schema's job output constraints. The [field rules](../src/Runner.Rattle/github_protocol/record_modes/README.md)
include the ignored timeline ID, which the queue uses locally.

After a forced worker stop the listener can also try to recover paged
logs. The [recovery gate](../src/Runner.Rattle/github_protocol/recovery_gate/README.md)
distinguishes an exception while listing files from a caught connection
failure. With files present the listener looks up the exact system
endpoint and initializes the client. Only a legacy job server can read
the timeline. The Run Service client lacks that interface.

The [filename reader](../src/Runner.Rattle/github_protocol/recovery_files/README.md)
keeps the last file for each record and signed page number. It can collect
page zero. The [upload pass](../src/Runner.Rattle/github_protocol/recovery_upload/README.md)
starts at one and stops at the first gap. A later failure can suppress
the final patch for newly created log references even after some page
bytes have been sent and their files deleted.

The [production gate](../src/Runner.Rattle/github_protocol/recovery_policy/README.md)
moves the Run Service check before initialization. With the same
available data, endpoint and connection results, it preserves the
timeline GET. Linux limits the input to a masked job spool and also
requires the ordinary endpoint lookup to pick the same unique row.
A case variant alongside the exact name can therefore suppress a read.

The [four requests](../src/Runner.Rattle/github_protocol/recovery_channel/README.md)
share the job credential. GET requests records with
`includeRecords=True`. GET and PATCH use the timeline ID from the job
message. The [record decision](../src/Runner.Rattle/github_protocol/recovery_record/README.md)
matches the spool against the timeline ID returned by the GET.
A matching record without a log can get a new log. An existing
reference requires a positive 32-bit ID on Linux. Recovery never
creates a missing timeline record.

The [Linux recovery pass](../src/Runner.Rattle/github_protocol/recovery_spool/README.md)
ignores the unfinished tail of the spool. A malformed complete line
invalidates the batch. A bad existing log ID or failed append stops
later sends and suppresses the PATCH for earlier new log references.
This can leave uploaded bytes without a published reference.

### Queue throttling

The [legacy connection](../src/Runner.Rattle/github_protocol/throttle_headers/README.md)
installs a report handler before the root execution context subscribes.
The handler needs nonempty first values for both `X-RateLimit-Delay` and
`X-RateLimit-Reset`. It parses the delay first. Even a malformed reset
can fail a response before the root subscribes. The Run Service branch
does not install this worker handler.

For [serialized callbacks](../src/Runner.Rattle/github_protocol/throttle_warning/README.md),
9,999 ms followed by 2 ms causes an immediate warning and another at
completion. Exactly 10,000 ms causes neither. Reaching ten recorded
warnings suppresses another issue entry, while a nonempty warning can
still be logged and a timeline update queued. The counter increment is
atomic. The check and assignment of the reported flag are separate,
so concurrent callbacks can both observe the flag clear. The integer
delay, formatted seconds, and interleaving remain runtime observations.

### Job telemetry

The [source inventory](../src/Runner.Rattle/github_protocol/telemetry.tsv)
distinguishes direct appends, appends through a local variable and the two
queue merges. The [guard](../src/Runner.Rattle/github_protocol/telemetry.py)
checks the receiving list, type and source range of each construction.
The [worker input models](../src/Runner.Rattle/github_protocol/telemetry_inputs/README.md)
separate a command warning from the first telemetry record for that command.
The [command history proof](../src/Runner.Rattle/github_protocol/command_history/README.md)
keeps at most one deprecation message per command family, in first-use
order. Warning flags and a missing command name do not change that order.
The [stop token proof](../src/Runner.Rattle/github_protocol/telemetry_exposure/README.md)
shows why a later masking pass can miss a token. Rejection happens before
mask registration. Even an accepted token only registers when longer than
six UTF-16 units. The private invalid-token message can exist in either case.

[Action preparation](../src/Runner.Rattle/github_protocol/resolution_events/README.md)
records an outer operation, including a successful early return on a
download watermark. Several HTTP attempts inside it do not add records.
[Grouping](../src/Runner.Rattle/github_protocol/resolution_policy/README.md)
determines whether preparation even enters that operation. With only
self references, legacy preparation can record success without a request,
while batched preparation skips the empty lookup.

The [result formatter](../src/Runner.Rattle/github_protocol/action_records/README.md)
uses two operations and nine reviewed outcomes. No action identifier,
credential or exception text enters that formatter. The original worker
can record additional exception class names. The
[failure rules](../src/Runner.Rattle/github_protocol/action_failures/README.md)
distinguish an unreadable 422 from a typed resolution failure and a
wrapped 404 from a propagated 403 on download.

The [parser comparison](../src/Runner.Rattle/github_protocol/comparison_policy/README.md)
can submit one diagnostic per parser family in sequential execution.
It keeps the legacy outcome, compares at most 50 non-null exception
messages per side, and suppresses a workflow mismatch during a cancellation
transition. The action wrapper instead skips comparison of a null shadow
result when neither side threw. Each family uses the same flag for a
mismatch and a comparison error.

The [workflow delegate](../src/Runner.Rattle/github_protocol/shadow_arguments/README.md)
converts [tokens](../src/Runner.Rattle/github_protocol/shadow_token/README.md),
[context](../src/Runner.Rattle/github_protocol/shadow_context/README.md) and
[function descriptors](../src/Runner.Rattle/github_protocol/shadow_functions/README.md)
in order. A conversion error counts as an evaluator exception. In the
compact context format, enumeration reads the original pair list while
[index construction](../src/Runner.Rattle/github_protocol/shadow_index/README.md)
can fail on duplicate keys. For example, [two keys](../src/Runner.Rattle/github_protocol/shadow_pair/README.md)
spelled `x` and `X` collide under tag 2 and coexist under tag 5. A
[freshly converted dictionary](../src/Runner.Rattle/github_protocol/shadow_probe/README.md)
rebuilds its own index. The local vector representation has a different
failure boundary for malformed pairs.

When both workflow evaluations succeed, the
[selected result check](../src/Runner.Rattle/github_protocol/shadow_method/README.md)
depends on the method. [Dictionary](../src/Runner.Rattle/github_protocol/shadow_dictionary/README.md)
order is immaterial. The [service list](../src/Runner.Rattle/github_protocol/shadow_services/README.md)
checks positions and aliases before each
[container](../src/Runner.Rattle/github_protocol/shadow_container/README.md).
[Volumes and ports](../src/Runner.Rattle/github_protocol/shadow_list/README.md)
also retain order. An environment URL uses the
[compact JSON text](../src/Runner.Rattle/github_protocol/shadow_scalar/README.md)
of each returned token. A serialization error here belongs to the comparator.

The action manifest wrapper [converts arguments and return values](../src/Runner.Rattle/github_protocol/manifest_bridge/README.md)
inside its second evaluation. This includes [rebuilding the definition](../src/Runner.Rattle/github_protocol/manifest_rebuild/README.md)
and processing [each composite child](../src/Runner.Rattle/github_protocol/manifest_children/README.md).
A child conversion can throw even though the eventual comparison inspects
only the count of converted steps. With two successful evaluations, a null
secondary return skips the [value comparison](../src/Runner.Rattle/github_protocol/manifest_result/README.md).
The [action diagnostic](../src/Runner.Rattle/github_protocol/manifest_observer/README.md)
has its own once-only flag and always preserves the primary result.

The [probe reports](../src/Runner.Rattle/github_protocol/probe_telemetry/README.md)
distinguish a failed group wait from a conversion error after earlier
results were appended. The recurring check's failure flag also follows
the original text comparison, including the surprising `http_OK` case.

The [completion proof](../src/Runner.Rattle/github_protocol/job_telemetry/README.md)
places worker messages first, then messages from a successful queue shutdown,
then a General message for a successfully read diagnostic file. Each message
passes through masking before dispatch. A failed deletion leaves an imported
message in the list. Forced listener completion omits job telemetry.

The [route and type proof](../src/Runner.Rattle/github_protocol/telemetry_policy/README.md)
uses the worker's inner job message. An outer broker assignment alone
does not select the completion format.

| Worker destination | Job messages | Step evidence |
| --- | --- | --- |
| Run Service | `telemetry` when nonempty, with `General`, `ActionCommand` or `ConnectivityCheck` | Task rows in `stepResults` can carry `action_name`, `ref` and `type` |
| Legacy event, plan version 8 or later | `jobTelemetry` even if empty. Omit the default type. Other types are `actionCommand` and `connectivityCheck` | `actionsStepsTelemetry` can be empty. Its action keys are `action`, `ref` and `type` |
| Older legacy plan or forced listener completion | No job telemetry | No step telemetry |

### Step telemetry and action metadata

The [field inventory](../src/Runner.Rattle/github_protocol/step_telemetry.tsv)
tracks the owning list, assignments, initializers and copies that feed
[18 step fields](../src/Runner.Rattle/github_protocol/step_telemetry/README.md).
The [initial values](../src/Runner.Rattle/github_protocol/step_origin/README.md)
come from step identity, stage, scope and action reference. A
[specialized handler](../src/Runner.Rattle/github_protocol/step_handlers/README.md)
can replace some of those values. A nullable flag set to false can
still be present even when a non-nullable false flag is omitted.

[Publication](../src/Runner.Rattle/github_protocol/step_projection/README.md)
requires a typed, unpublished step for a new legacy telemetry entry.
A Run Service task result can copy each property separately even when
the step has no type yet or a metric was already published. A step
conclusion alone does not decide which action attributes are present.

The [message paths](../src/Runner.Rattle/github_protocol/step_messages/README.md)
have different exposure risks. Ordinary nonembedded warnings and errors
reach the list after masking and clipping to 256 UTF-16 units. The
fallback Git diagnostic can append a whole line before output masking,
including on an embedded step. The ordinary loop checks its limit
after appending. Three direct lines and one ordinary issue can therefore
produce four messages.

The final job mask pass does not traverse the step list, task attributes
or the earlier diagnostic trace. Treat raw Git lines, action paths, shell
commands, hook paths and exception details as potentially sensitive.
The proofs verify which supplied data reaches each field. They cannot
establish that an arbitrary string is safe to transmit.

### Step output and the live console

The reference [handler schedule](../src/Runner.Rattle/github_protocol/detail_stage/README.md)
places command file initialization before input evaluation in an
ordinary action. The job hook initializes those files after printing
its details and populating telemetry. A preparation error can therefore
leave different traces. Processing the files in a finalizer begins only
when the worker enters the protected execution block.

The [default action printer](../src/Runner.Rattle/github_protocol/action_details/README.md)
skips empty input values while retaining an environment row for an empty
value. Its post action writes only the cleanup message. The
[script override](../src/Runner.Rattle/github_protocol/script_details/README.md)
also handles completed hooks. It selects a quoted path for a hook and
the [first script line](../src/Runner.Rattle/github_protocol/script_title/README.md)
for a script action. Either CR or LF ends the title. In the
[colored script body](../src/Runner.Rattle/github_protocol/script_body/README.md)
a bare CR stays in the output. A shell lookup failure can occur after
the body and before the group closes.

These are reference observations. The Linux worker omits the detailed
header dumps. The [write projection](../src/Runner.Rattle/github_protocol/detail_output/README.md)
takes already masked text and carries a write's starting line number
to the console. A full queue can suppress that copy without changing
the preceding log writes. The contracts give no permission to expose
raw script text, environment values or inputs.

A [step journal record](../src/Runner.Rattle/github_protocol/stream_delivery/README.md)
uses a runner-owned header before the bytes of each line. The Linux
preview consumes complete records and retains a trailing fragment
unless the terminal read is short. A full final block leads to a sealing
read, including when the snapshot has no remaining bytes. Each
continuation reduces the terminal budget. Both drains service stderr
first when both streams have a ready line. A local LF inserted between
two unfinished tails leaves the full 32 MiB child byte budget available.

The [live queue](../src/Runner.Rattle/github_protocol/live_queue/README.md)
tracks ordering, line numbers, truncation and dropped batches. A normal
pass can collect 501 lines. A shutdown pass keeps the final two 100-line
groups per step, counting a partial group. The
[production queue proofs](../src/Runner.Rattle/github_protocol/console_policy/README.md)
relate the Linux remaining-line budget to the C# group count. They check
the 1,024-unit UTF-16 cutoff even when it splits a supplementary character.
Linux emits U+FFFD before the three dots in that case.

The [connection rules](../src/Runner.Rattle/github_protocol/feed_open/README.md)
select the socket separately from Results uploads. A legacy job can use
the Actions feed without a Results endpoint. A Results-only job needs
the receiver to start its own live socket and never uses the Actions
REST fallback.

An Actions send exception counts once per batch, even when the sender
has already delivered a fragment. [Fallback](../src/Runner.Rattle/github_protocol/feed_delivery/README.md)
replays the complete batch over REST unless canceled. After more than
five attempts, an integer failure percentage above 50 triggers a
[close request](../src/Runner.Rattle/github_protocol/feed_close/README.md).
For example, 51 failures in 101 attempts truncate to 50 and leave
the socket eligible to reconnect.

The [production checks](../src/Runner.Rattle/github_protocol/feed_policy/README.md)
cover the fallback, the signed 32-bit close test and the leading
scheme offset. They expose a deliberate difference in URL handling.
The [original conversion](../src/Runner.Rattle/github_protocol/feed_url/README.md)
also replaces lowercase HTTP schemes inside the query. The Linux
adapter preserves the bytes after the leading scheme. These proofs
leave the host's actual sends, timers and delivery guarantees open.

### Background steps

Two views of a step name affect the result. The [timeline plan](../src/Runner.Rattle/github_protocol/background_plan/README.md)
resolves external IDs case-insensitively. The [coordinator](../src/Runner.Rattle/github_protocol/background_run/README.md)
looks up exact names. A named wait can therefore report a target in
the timeline and still log that it found no task. An all-unknown
target list produces an empty array. Omitting the list removes that
field. The [wire proof](../src/Runner.Rattle/github_protocol/background_wire/README.md)
checks this distinction across legacy timeline records, Results updates
and Run Service completion. Only the first two include a parallel group.

The [process model](../src/Runner.Rattle/github_protocol/process_policy/README.md)
checks timeout conversion, slot admission and the effect of continuation
on a step's exit status. After the optional grace wait returns, a cancel
control marks every requested name completed and flushes deferred data
even from targets that finished before the request. It discards the
intermediate aggregate and returns success even if a target ultimately
fails. A queued task can throw on entering the semaphore. If that
cancellation escapes the wait, the flush and the normal
[completion messages](../src/Runner.Rattle/github_protocol/background_messages/README.md)
never run. The [result rules](../src/Runner.Rattle/github_protocol/background_policy/README.md)
separate a step timeout from job cancellation. The final sweep
examines every registered task before post actions, including those
already waited for. It skips an explicitly canceled task only when that
task actually ended canceled. The source guard checks the full methods
for these decisions, including the flush after an optional grace wait.
It also tracks all 11 methods declared by the pinned coordinator.

The [history proof](../src/Runner.Rattle/github_protocol/background_history/README.md)
tracks one exact name and its case-insensitive reporting matches across
a sequence of controls and registrations. An early request can mark a
missing name completed. Registering it later does not clear that mark,
so the final sweep can omit the wait and still inspect the available
result. This depends on receiving such a job from the service. After a
grace timeout, the first flush can also precede the final child result.

### Files and upload queues

The [Results file queue](../src/Runner.Rattle/github_protocol/results_bridge/README.md)
checks readiness twice. An early refusal can delete a disposable file.
A handler that finds delivery disabled after admission keeps the file.
The [forwarding proof](../src/Runner.Rattle/github_protocol/results_envelope/README.md)
follows the plan, job, step and path arguments through all four uploaders.
A summary reports the file size. A final log reports the cumulative
line count. A diagnostic archive sends no completion metadata.

For workflow updates, the client [groups Task records](../src/Runner.Rattle/github_protocol/results_groups/README.md)
by nullable parent GUID. The first encountered group gets the first
available change number. [A failed request](../src/Runner.Rattle/github_protocol/results_batch/README.md)
consumes its number and prevents later groups in that batch from
being sent. It does not by itself prevent the next batch.

The [delivery contract](../src/Runner.Rattle/github_protocol/results_delivery/README.md)
checks the production threshold and metadata reader. A final 401
prevents a metadata acknowledgement. On other delivered statuses the
caller needs a decoded object with `Ok` true. This check is separate
from the signed URL reply and the blob PUT status. The
[history proof](../src/Runner.Rattle/github_protocol/results_history/README.md)
combines step and upload failures. When the client is available, Results-only jobs keep sending
after any number of failures. Dual-service jobs stop new Results
delivery after four failed operations. Successes do not reset the count.

On a healthy Results-only job, the worker can send a successful setup or
foreground completion together with the next foreground start. Setup starts
separately and a job-start hook prevents setup pairing. Both tasks must belong to
this job and have distinct IDs. The worker sends both records in order before
the next step runs. The request consumes one `ChangeOrder`, even if rejected.
After a failure, later records go individually. The worker never resends a
rejected pair as two new requests.

The [pairing rule](../src/Runner.Rattle/github_protocol/results_delivery/src/lib.rt)
requires two positive change numbers left and a successor ready to start.
Single updates can use the last number, `Int32.MaxValue`. The proof assumes
the caller's readiness and ID checks. The [worker fixture](../src/Runner.Rattle/tests/protocol_smoke.py)
tests those boundaries, reporting visibility and cancellation during delivery.

The [paging proof](../src/Runner.Rattle/github_protocol/log_pages/src/lib.rt)
follows every masked row to both destinations. A timeline page rotates
at 8 MiB and a Results block at 2 MiB. The count includes the timestamp
and message. The UTF-8 preamble and the writer's line terminator only
contribute to the stored size. A row that crosses the threshold stays
intact in the file it closes.

For example, a single 9 MiB row produces **two files for each sink**.
The second contains only a preamble. The [file queue](../src/Runner.Rattle/github_protocol/log_dispatch/src/lib.rt)
still finalizes the second Results block. The line count becomes due
after the last successful storage operation. A job that never wrote
anything produces no files.

The worker can also send [connectivity telemetry](../src/Runner.Rattle/github_protocol/worker_probes/src/lib.rt).
The one-shot HTTP lists omit the job token. A recurring check can use
it. In the pinned C# code, the helper returns `http_OK` while the flag
test compares against `OK`. Even that successful HTTP sample sets
`HasFailure`. The [broker socket probe](../src/Runner.Rattle/github_protocol/broker_probe/src/lib.rt)
reports connection success and counted fragments separately from
the listener's session state.

### Inspecting a running job

The original runner can wait for a debugger when the job enables
it. The [startup proof](../src/Runner.Rattle/github_protocol/dap_startup/README.md)
separates relay connection time from the later configuration wait.
A [transport failure](../src/Runner.Rattle/github_protocol/dap_disconnect/README.md)
can claim a single infrastructure report, even if both the subscription
and an immediate status check see the failure. The Linux replacement
has no live debugger tunnel. These contracts describe the upstream
behavior a future implementation needs to preserve.

The [bridge](../src/Runner.Rattle/github_protocol/dap_route/README.md)
distinguishes an already upgraded stream from an HTTP upgrade. Only
the four exact bytes `GET ` select the HTTP path. The subsequent
[request test](../src/Runner.Rattle/github_protocol/dap_upgrade/README.md)
requires at least three space-separated fields and does not check
the version token. A blank line after 63 distinct [header names](../src/Runner.Rattle/github_protocol/dap_headers/README.md)
can finish the request. Adding a 64th name triggers rejection before
the next read.

A [step pause](../src/Runner.Rattle/github_protocol/dap_pause/README.md)
can outlive the client connection. A reconnect can replay the stopped
event. A [disconnect request](../src/Runner.Rattle/github_protocol/dap_control/README.md)
explicitly terminates the session and signals the pending command.
Continue and Next wake only a paused step. Next also arms the following
pause, including the final inspection. [Shutdown](../src/Runner.Rattle/github_protocol/dap_shutdown/README.md)
gives the relay, bridge and listener distinct wait budgets.

The [debugger](../src/Runner.Rattle/github_protocol/dap_exchange/README.md)
uses the Debug Adapter Protocol. The [stack](../src/Runner.Rattle/github_protocol/dap_stack/README.md)
always includes frame 1. Completed steps follow in reverse order with
stable IDs starting at 1000. They retain their recorded line numbers.
Only frame 1 can supply a live [inspection context](../src/Runner.Rattle/github_protocol/dap_inspect/README.md).
For `scopes`, omitting the argument object selects that frame. Sending
an empty object defaults the frame ID to zero and yields an empty list.

The ten [scope references](../src/Runner.Rattle/github_protocol/dap_scopes/README.md)
have permanent positions. Missing values leave holes. The provider
resets [dynamic references](../src/Runner.Rattle/github_protocol/dap_paths/README.md)
to 101 at each eligible step. A [secret child](../src/Runner.Rattle/github_protocol/dap_values/README.md)
retains its name and evaluation path. Its value is `***`, its type is
`string` and its reference is zero, even for a collection. The
[evaluation response](../src/Runner.Rattle/github_protocol/dap_evaluate/README.md)
can carry an error as text inside a successful protocol envelope.

The [command parser](../src/Runner.Rattle/github_protocol/dap_repl/README.md)
recognizes bare `help`, `help(` and `run(` after trimming. Bare `run`
reaches expression evaluation. After command recognition a parse
failure returns an error body. The [argument scan](../src/Runner.Rattle/github_protocol/dap_arguments/README.md)
keeps commas inside quotes and braces. [String decoding](../src/Runner.Rattle/github_protocol/dap_literal/README.md)
then removes escape backslashes one UTF-16 code unit at a time.

Source reference 1 identifies [an in-memory execution.yml](../src/Runner.Rattle/github_protocol/dap_source/README.md).
Its [three sections](../src/Runner.Rattle/github_protocol/dap_layout/README.md)
always include setup on line 2 and completion on line 7 plus the number
of nonsynthetic rows. Quoting keeps each display name on one line.
The [post-action predictor](../src/Runner.Rattle/github_protocol/dap_predict/README.md)
reserves IDs before loading a definition. Even a failed load prevents
a later duplicate from producing a predicted row. Successful predictions
appear in reverse order and retain their [display names](../src/Runner.Rattle/github_protocol/dap_names/README.md)
when claimed. These contracts describe the pinned worker's debugger.
They take host masking and object identity as inputs. They do not
establish that a debugger or tunnel is available in the Linux port.

### Custom image requests

The [image request](../src/Runner.Rattle/github_protocol/snapshot_compare/README.md)
can be a name or a mapping. A missing version defaults to `1.*`.
If a supplied version reaches the primary converter and fails its
[version check](../src/Runner.Rattle/github_protocol/snapshot_version/README.md),
the worker drops the version field. The comparison converter reports
a validation error. The primary result remains authoritative.

The worker checks [eligibility](../src/Runner.Rattle/github_protocol/snapshot_preflight/README.md)
during setup. It evaluates the [condition](../src/Runner.Rattle/github_protocol/snapshot_condition/README.md)
as a post step. If both extensions were registered, the job completion
hook runs before the image step. On success the worker writes
[`.snapshot/request.json`](../src/Runner.Rattle/github_protocol/snapshot_request/README.md)
under the runner root. An output error can [fail the step](../src/Runner.Rattle/github_protocol/snapshot_result/README.md)
after the file has been saved. The messages acknowledge the request.
Image creation on the host is outside this contract.

### Diagnostic archive

The [debug flag](../src/Runner.Rattle/github_protocol/diagnostic_run/README.md)
comes from `ACTIONS_RUNNER_DEBUG`. A job variable wins even if empty.
Only a missing key can inherit a string from the `vars` context.
The [file selection](../src/Runner.Rattle/github_protocol/diagnostic_files/README.md)
includes worker logs from 30 seconds before job start, runner logs from
job start and the last runner log before that instant.

The worker [zips the staging directory](../src/Runner.Rattle/github_protocol/diagnostic_bundle/README.md)
before saving this run's [metadata](../src/Runner.Rattle/github_protocol/diagnostic_metadata/README.md).
Files left in that directory can enter the ZIP. The metadata reports
the result of the `Complete job` child at that instant, often `Unknown`
even when the job has already failed.

The [parent job queues](../src/Runner.Rattle/github_protocol/diagnostic_queue/README.md)
the JSON and ZIP for the timeline, then the ZIP again for Results.
The last call rechecks the file even when Results is disabled. An
exception there leaves both timeline entries in place. The completion
notice can precede the actual storage transfer.

### Docker action environment

The [manifest reader](../src/Runner.Rattle/github_protocol/docker_environment/README.md)
defers an expression key while keeping its value under the string schema.
After expansion the evaluator checks the keys again, ignoring case. If
two entries become `FOO` and `foo`, the second value is skipped and the
whole mapping fails. The [Linux handler](../src/Runner.Rattle/github_protocol/docker_entries/README.md)
receives only a successfully evaluated mapping. It preserves an existing
`FOO`, even when empty, and may still add a manifest entry named `foo`.

The [action path check](../src/Runner.Rattle/github_protocol/action_mounts/README.md)
uses a whole environment value. A Linux directory can match exactly or as
a prefix followed by a slash. The runner never searches inside arguments.
It registers temp, home, workflow, file commands and workspace in order.
The last matching registration wins even when its root is shorter.
The original adds a Docker socket volume without a translation rule.
The Linux port omits that volume.

Both the CLI and the hook translate the same [generated command paths](../src/Runner.Rattle/github_protocol/action_exports/README.md).
For example, if workspace and temp are both `/t`, the key `GITHUB_OUTPUT`
can refer to `/github/workspace/_runner_file_commands/4.output`.
With disjoint roots the same file appears at `/github/file_commands/4.output`.
The [filename contracts](../src/Runner.Rattle/github_protocol/action_delivery/README.md)
distinguish the pinned GUID suffix from local invocation numbers.
The CLI forwards ordinary values by key. It generates explicit assignments
for command paths and fixed home and workspace values. The hook receives
the projected dictionary. The mapping for reading artifact declarations
comes from the job container.

### Job-local artifact declarations

The worker initializes both [artifact files](../src/Runner.Rattle/github_protocol/subject_files/README.md)
before the step starts. With the feature enabled, the list shows the
earlier job state. Processing ignores edits to that list. It accepts
up to 1 MiB of declarations from `GITHUB_ARTIFACTS`.

The [line parser](../src/Runner.Rattle/github_protocol/subject_lines/README.md)
checks explicit schemes before testing a bare OCI digest. For example,
`r@sha256:1` is a file name while `oci://r@sha256:1` fails the digest
length check. `file://` forces file interpretation even for a path with
a complete digest suffix. A valid declaration records the subject in
the job. It creates no registry or artifact upload request.

The [history proof](../src/Runner.Rattle/github_protocol/subject_history/README.md)
tracks two phases. A parse error preserves the previous job dictionary.
After parsing succeeds, the worker merges entries in file order.
A later conflict preserves earlier insertions. At the 500-name cap a
repeated name and digest still succeeds, even with a different kind.

The [mount table](../src/Runner.Rattle/github_protocol/subject_mounts/README.md)
used to export environment variables to a Docker action belongs to
that action. During file processing the pinned worker uses the job
container, if present. The first matching path mapping wins. An
absolute path for that container must resolve to a different host path.
The [file subject](../src/Runner.Rattle/github_protocol/subject_paths/README.md)
uses the host basename and a formatted digest. The filesystem supplies
the resolved path and hash bytes.

The [next list](../src/Runner.Rattle/github_protocol/subject_list/README.md)
contains version 1 and the subjects in [UTF-16 ordinal order](../src/Runner.Rattle/github_protocol/subject_order/README.md).
This affects names containing supplementary characters. For example,
U+10000 sorts before U+E000. The worker writes compact UTF-8 without a
byte-order mark.

### Built-in artifact plugins

The upload path depends on whether the plugin enumerated a directory
or received a single file. It [cuts the file path](../src/Runner.Rattle/github_protocol/upload_prefix/README.md)
by the stored parent length plus one UTF-16 unit. An
[upload event](../src/Runner.Rattle/github_protocol/upload_item/README.md)
keeps repeated separators while the item query collapses them.

The [parallel transfer](../src/Runner.Rattle/github_protocol/transfer_batch/README.md)
waits for every worker and merges failures in launch order. A returned
multi-chunk send can emit [progress](../src/Runner.Rattle/github_protocol/transfer_events/README.md)
before the SDK checks its status. The [monitor](../src/Runner.Rattle/github_protocol/transfer_monitor/README.md)
suppresses a periodic summary when it drained progress in that interval.

The [catalog proof](../src/Runner.Rattle/github_protocol/upload_catalog/README.md)
distinguishes a missing location from a location whose minimum API exceeds 1.0.
With a usable version, revision two is the first 1.0 endpoint that allows
gzip. The two [upload overloads](../src/Runner.Rattle/github_protocol/upload_entry/README.md)
consult that capability independently. The [complete range examples](../src/Runner.Rattle/github_protocol/upload_transfer/README.md)
show how the same input produces a plain or compressed PUT. A bare PUT
skips the two capability calls and still requires a valid request version.

The [PUT proof](../src/Runner.Rattle/github_protocol/file_upload/README.md)
ties each Content-Range to the exact source bytes, including a short final
chunk. A successful upload at the HTTP layer can still trigger a file retry.
For example, a returned 200 queues the file while 201 adds its original size.
The [batch proof](../src/Runner.Rattle/github_protocol/upload_attempts/README.md)
tracks the retained IDs, the published size and what happens on exceptions.

On download, a new plugin instance can try each file three times. Its
[outer retry path](../src/Runner.Rattle/github_protocol/file_download/README.md)
references an uninitialized upload token source before the advertised
second pass. These rules cover the runner's own plugins. JavaScript
actions handle their own transfers.

### Masking and annotations

The [worker](../src/Runner.Rattle/github_protocol/mask_setup/README.md) registers
secret variables, regex hints and endpoint parameters in that order.
An invalid regex can stop the worker before any step starts. A successful
pattern also registers its literal spelling. The [encoder contracts](../src/Runner.Rattle/github_protocol/mask_encoders/README.md)
distinguish UTF-8 byte shifts from UTF-16 cutoffs. They also link the
[registration decision](../src/Runner.Rattle/command_rules/src/lib.rt)
to the two sets in `SecretMasker.AddValue`. For example, a Base64 string
can first enter the literal set as an encoding. Registering that string
as an original then generates its own encodings without adding a second
copy to the scan order. The proof assumes an accurate membership lookup
and fixed encoders. The [replacement rules](../src/Runner.Rattle/github_protocol/redaction/README.md)
cover adjacent intervals and zero-width matches, including a match at
the end of a string. [Local policies](../src/Runner.Rattle/github_protocol/mask_policy/README.md)
separately constrain resource use and which diagnostic may leave a worker
that has yet to finish masking setup.

A [multiline variable](../src/Runner.Rattle/github_protocol/variable_secrets/README.md)
contributes its entire trimmed value before its individual nonempty
trimmed lines. Encoding the whole value can span a line break. The
Linux runner retains the untrimmed original too when trimming shortens
a nonempty secret. The Linux exemption tests the two debug names and
literal Boolean values with ASCII case folding. The C# worker uses
the name alone with an ordinal case-insensitive comparison. The proof
identifies when different name or trim observations could change coverage.

The worker splits [command properties](../src/Runner.Rattle/github_protocol/command_entries/README.md)
before unescaping them. Modern commands trim the whole suffix. Legacy
commands preserve leading and trailing spaces. Both accept `=a==b=` as
key `a` with value `b=`. The [two field boundaries](../src/Runner.Rattle/github_protocol/command_properties/README.md)
are checked against an independent parser for the original split options.

The [command registry and dispatch proof](../src/Runner.Rattle/github_protocol/command_routing/README.md)
checks the worker's production choices for the original spelling and
for extension echo. Disabling enhanced annotations skips the exact
lowercase `notice` before a stop token can resume processing.
A case variant reaches the normal case-insensitive lookup. When an
extension suppresses echo, enabling it on the step cannot expose the
raw line. A nonblank mask command can emit only the fixed marker.
The manager outputs accepted stop and resume lines separately after
applying the current masks.

Changing [echo](../src/Runner.Rattle/github_protocol/command_feedback/README.md)
uses the old state for the command itself. A child inherits its
parent's setting, and a separate global debug switch controls
confirmations. [Debug output](../src/Runner.Rattle/github_protocol/command_debug/README.md)
normalizes CRLF, keeps empty lines and prefixes each line before
masking. Group commands use one output call instead.

For an [annotation's file property](../src/Runner.Rattle/github_protocol/issue_projection/README.md)
the worker uses the action container when supplied, otherwise the job
container. It translates the path toward the host once. A path below
the workspace becomes relative even when the file does not exist.
An exact workspace match keeps the translated path and can still
assign the repository. A missing workspace faults for a nonempty
file. The empty string instead matches a leading slash. The production
prefix calculation is checked against the Linux ordinal comparison
for every byte sequence. A second proof connects the two production
field choices to string comparison for every in-bounds cut. The native
worker preserves a secret match on the supplied or translated value
for later masking.

[Matcher commands](../src/Runner.Rattle/github_protocol/matcher_commands/README.md)
update the [root registry](../src/Runner.Rattle/github_protocol/matcher_registry/README.md)
before notifying active managers. Adding A and B in that order puts
A first in a fresh manager. An [existing manager](../src/Runner.Rattle/github_protocol/matcher_events/README.md)
receives two successive prepends and checks B first. The distinction
matters when both definitions match the same line. A failed subscriber
can leave the root updated and an active manager only partly updated.

[Multiline matching](../src/Runner.Rattle/github_protocol/matcher_state/README.md)
can produce a match that resets competing owners even if the worker
subsequently discards its message. [Problem matcher output](../src/Runner.Rattle/github_protocol/matcher_output/README.md)
uses decimal coordinates limited to signed 32-bit range. [Workflow
commands](../src/Runner.Rattle/github_protocol/issue_metadata/README.md) retain the
original coordinate strings during validation. For example, `01` and
`1` compare unequal for the multiline column check despite parsing to
the same integer. The [completion model](../src/Runner.Rattle/github_protocol/completion/README.md)
follows the resulting metadata to a GitHub annotation.

### Which credential goes where

| Operation | Address and authority |
| --- | --- |
| Registration or removal | A supplied runner token or PAT exchange selects a scoped registration credential. The tenant exchange and admin requests use RemoteAuth. |
| Session and reference acquisition | Runner OAuth. Migration determines which stored credential can be selected. |
| Modern renewal and completion | The job's unique `SystemVssConnection` URL **and** the OAuth access token from that same row. A missing job connection cannot fall back to the runner credential. |
| Legacy renewal | The runner's job-request connection, pool and request ID, with an all-zero lock GUID. Only renewal may send the orchestration ID. Completion uses a text result and also depends on the plan version. |
| Launch and Results | Each uses its own service URL and the selected job token. Neither URL substitutes for the other. |
| Action archive | The resolved download token or the applicable fallback, subject to the archive's authorization rule. |
| Signed log and summary storage | The returned signed URL authorizes storage. No job bearer is forwarded to the signed upload. Metadata uses the Results client separately. |

## Package index

| Review area | Specifications |
| --- | --- |
| Container and HTTP clients | [Container manager selection](../src/Runner.Rattle/github_protocol/hook_switch/README.md), [HTTP client ownership](../src/Runner.Rattle/github_protocol/raw_pipeline/README.md) |
| Debugger command input | [Debugger commands](../src/Runner.Rattle/github_protocol/dap_repl/README.md), [Argument splitting](../src/Runner.Rattle/github_protocol/dap_arguments/README.md), [Quoted arguments](../src/Runner.Rattle/github_protocol/dap_literal/README.md) |
| Service cache writes | [Merge the server’s mapping rows and choose zones](../src/Runner.Rattle/github_protocol/access_refresh/README.md), [Keep missing and empty mapping directories distinct](../src/Runner.Rattle/github_protocol/mapping_xml/README.md), [Project version fields and nested locations into the XML cache](../src/Runner.Rattle/github_protocol/service_xml/README.md) |
| Discovery after persistence | [Connect cache write failure to the next service request](../src/Runner.Rattle/github_protocol/cache_commit/README.md), [Derive a discovery GET from both cache observations](../src/Runner.Rattle/github_protocol/cache_discovery/README.md) |
| Credential challenges | [Credential provider creation and initial token cache](../src/Runner.Rattle/github_protocol/token_seed/README.md), [Challenge header selection across retries](../src/Runner.Rattle/github_protocol/challenge_headers/README.md), [Token callbacks and refresh effects across HTTP sends](../src/Runner.Rattle/github_protocol/challenge_step/README.md), [Cache and authorization header after refresh](../src/Runner.Rattle/github_protocol/token_replay/README.md) |
| Response identity | [Response user identity and GUID assignment](../src/Runner.Rattle/github_protocol/token_subject/README.md), [Token validation, storage and cache invalidation](../src/Runner.Rattle/github_protocol/token_validation/README.md), [Unauthorized response disposal, metadata and message](../src/Runner.Rattle/github_protocol/challenge_finish/README.md) |
| Composite action batching | [One ordered lookup across sibling composite actions](../src/Runner.Rattle/github_protocol/action_batch/README.md), [Action lookup before downloading or descending into child groups](../src/Runner.Rattle/github_protocol/action_lookahead/README.md) |
| Completion and lease overlap | [Lease timer during worker completion](../src/Runner.Rattle/github_protocol/lease_overlap/README.md) |
| Startup | [Command inputs and JIT imports](../src/Runner.Rattle/github_protocol/startup/README.md), [primary and migrated identity](../src/Runner.Rattle/github_protocol/settings/README.md), [migrated broker session](../src/Runner.Rattle/github_protocol/broker_trial/README.md), [broker session replies and deletion](../src/Runner.Rattle/github_protocol/broker_creation/README.md) |
| Polling | [Credential-specific errors](../src/Runner.Rattle/github_protocol/poll_failures/README.md), [retry windows, recovery and message history](../src/Runner.Rattle/github_protocol/polling/README.md) |
| Action execution | [Handler and Node version](../src/Runner.Rattle/github_protocol/action_runtime/README.md), [service environment](../src/Runner.Rattle/github_protocol/child_environment/README.md), [Linux process arguments](../src/Runner.Rattle/github_protocol/process_arguments/README.md), [Hook execution](../src/Runner.Rattle/github_protocol/hook_execution/README.md), [Publishing hook context](../src/Runner.Rattle/github_protocol/hook_context/README.md), [Docker action path precedence](../src/Runner.Rattle/github_protocol/action_mounts/README.md), [action mounts and options](../src/Runner.Rattle/github_protocol/action_delivery/README.md), [overlapping directories](../src/Runner.Rattle/github_protocol/action_exports/README.md), [built-in plugin allowlists](../src/Runner.Rattle/github_protocol/plugin_catalog/README.md), [plugin invocation and exit](../src/Runner.Rattle/github_protocol/plugin_host/README.md), [plugin inputs and command scope](../src/Runner.Rattle/github_protocol/plugin_context/README.md), [plugin VSS connection](../src/Runner.Rattle/github_protocol/plugin_service/README.md), [plugin inputs and context lookups](../src/Runner.Rattle/github_protocol/plugin_values/README.md), [plugin command encoding](../src/Runner.Rattle/github_protocol/plugin_wire/README.md), [plugin debug lines](../src/Runner.Rattle/github_protocol/plugin_debug/README.md), [hook reply types and context effects](../src/Runner.Rattle/github_protocol/hook_members/README.md), [event payload writes](../src/Runner.Rattle/github_protocol/webhook_payload/README.md), [action field visibility](../src/Runner.Rattle/github_protocol/action_history/README.md), [repository and ref assignment](../src/Runner.Rattle/github_protocol/action_identity/README.md), [job setup order](../src/Runner.Rattle/github_protocol/job_setup/README.md), [setup failures and queue release](../src/Runner.Rattle/github_protocol/job_admission/README.md), [worker context access](../src/Runner.Rattle/github_protocol/context_access/README.md), [setup context reads](../src/Runner.Rattle/github_protocol/context_setup/README.md), [working directory selection](../src/Runner.Rattle/github_protocol/context_directory/README.md), [job environment writes](../src/Runner.Rattle/github_protocol/job_environment/README.md), [hook eligibility](../src/Runner.Rattle/github_protocol/hook_schedule/README.md), [event content and delivery](../src/Runner.Rattle/github_protocol/event_encoding/README.md), [repeated event file writes](../src/Runner.Rattle/github_protocol/event_replay/README.md), [manifest exception arguments and load precedence](../src/Runner.Rattle/github_protocol/manifest_failure/README.md), [manifest error collection](../src/Runner.Rattle/github_protocol/manifest_errors/README.md), [manifest key spelling](../src/Runner.Rattle/github_protocol/manifest_keys/README.md), [token assertions and deferred runs conversion](../src/Runner.Rattle/github_protocol/manifest_access/README.md), [handler membership against the schema](../src/Runner.Rattle/github_protocol/manifest_membership/README.md), [runs alternatives and early errors](../src/Runner.Rattle/github_protocol/manifest_schema/README.md), [converted action hooks](../src/Runner.Rattle/github_protocol/manifest_lifecycle/README.md), [composite script conversion](../src/Runner.Rattle/github_protocol/script_projection/README.md), [manifest comparison coverage](../src/Runner.Rattle/github_protocol/manifest_equality/README.md), [composite step key admission](../src/Runner.Rattle/github_protocol/composite_keys/README.md), [composite step required fields](../src/Runner.Rattle/github_protocol/composite_shape/README.md), [composite step reader diagnostics](../src/Runner.Rattle/github_protocol/composite_reader/README.md), [template scalar validation](../src/Runner.Rattle/github_protocol/template_validation/README.md), [input and output metadata](../src/Runner.Rattle/github_protocol/manifest_metadata/README.md), [input warning order and spelling](../src/Runner.Rattle/github_protocol/input_warnings/README.md), [Output metadata and publication](../src/Runner.Rattle/github_protocol/output_keys/README.md), [Metadata expression contexts](../src/Runner.Rattle/github_protocol/metadata_scope/README.md), [Input metadata classification](../src/Runner.Rattle/github_protocol/input_fields/README.md), [Default expression roots and functions](../src/Runner.Rattle/github_protocol/input_scope/README.md), [Input warning phases](../src/Runner.Rattle/github_protocol/input_warning_policy/README.md), [Node helper startup](../src/Runner.Rattle/github_protocol/node_deadline/README.md) |
| Worker output | [Action commands](../src/Runner.Rattle/github_protocol/commands/README.md), [file commands and summaries](../src/Runner.Rattle/github_protocol/command_files/README.md), [masking and log destinations](../src/Runner.Rattle/github_protocol/redaction/README.md), [First-use history](../src/Runner.Rattle/github_protocol/command_history/README.md), [two-field parsing](../src/Runner.Rattle/github_protocol/split_pair/README.md), [command property boundaries](../src/Runner.Rattle/github_protocol/command_properties/README.md), [property lists](../src/Runner.Rattle/github_protocol/command_entries/README.md), [debug and group writes](../src/Runner.Rattle/github_protocol/command_debug/README.md), [echo state and debug confirmations](../src/Runner.Rattle/github_protocol/command_feedback/README.md), [command routing and masked echo](../src/Runner.Rattle/github_protocol/command_routing/README.md), [environment command outcomes](../src/Runner.Rattle/github_protocol/environment_command/README.md) |
| Secret registration | [Setup order](../src/Runner.Rattle/github_protocol/mask_setup/README.md), [encoded forms](../src/Runner.Rattle/github_protocol/mask_encoders/README.md), [resource and disclosure policies](../src/Runner.Rattle/github_protocol/mask_policy/README.md), [Whole and multiline variables](../src/Runner.Rattle/github_protocol/variable_secrets/README.md) |
| Labels and annotations | [Step names](../src/Runner.Rattle/github_protocol/step_names/README.md), [issue metadata](../src/Runner.Rattle/github_protocol/issue_metadata/README.md), [multiline match state](../src/Runner.Rattle/github_protocol/matcher_state/README.md), [matcher output](../src/Runner.Rattle/github_protocol/matcher_output/README.md), [matcher commands](../src/Runner.Rattle/github_protocol/matcher_commands/README.md), [matcher registry](../src/Runner.Rattle/github_protocol/matcher_registry/README.md), [active matcher events](../src/Runner.Rattle/github_protocol/matcher_events/README.md), [container paths and repository attribution](../src/Runner.Rattle/github_protocol/issue_projection/README.md) |
| Debugger protocol | [Stream and bridge framing](../src/Runner.Rattle/github_protocol/dap_frames/README.md), [correlation, sequencing and events](../src/Runner.Rattle/github_protocol/dap_exchange/README.md), [scope visibility](../src/Runner.Rattle/github_protocol/dap_scopes/README.md), [variable paths and references](../src/Runner.Rattle/github_protocol/dap_paths/README.md), [value redaction](../src/Runner.Rattle/github_protocol/dap_values/README.md), [frame access](../src/Runner.Rattle/github_protocol/dap_inspect/README.md), [evaluation responses](../src/Runner.Rattle/github_protocol/dap_evaluate/README.md) |
| Debugger transport | [four-byte probe and replay](../src/Runner.Rattle/github_protocol/dap_preface/README.md), [bridge protocol selection](../src/Runner.Rattle/github_protocol/dap_route/README.md), [HTTP header limits and folding](../src/Runner.Rattle/github_protocol/dap_headers/README.md), [HTTP upgrade checks](../src/Runner.Rattle/github_protocol/dap_upgrade/README.md), [HTTP and direct socket outcomes](../src/Runner.Rattle/github_protocol/dap_reply/README.md), [bridge client lifetime](../src/Runner.Rattle/github_protocol/dap_session/README.md) |
| Debugger lifetime | [tunnel authority and port selection](../src/Runner.Rattle/github_protocol/dap_tunnel/README.md), [setup and cancellation](../src/Runner.Rattle/github_protocol/dap_startup/README.md), [one-time relay failure reporting](../src/Runner.Rattle/github_protocol/dap_disconnect/README.md), [session control and reconnect](../src/Runner.Rattle/github_protocol/dap_control/README.md), [step pauses and final exit](../src/Runner.Rattle/github_protocol/dap_pause/README.md), [shutdown and timeout ordering](../src/Runner.Rattle/github_protocol/dap_shutdown/README.md) |
| Debugger source | [source requests](../src/Runner.Rattle/github_protocol/dap_source/README.md), [YAML quoting](../src/Runner.Rattle/github_protocol/dap_quote/README.md), [sections and line numbers](../src/Runner.Rattle/github_protocol/dap_layout/README.md), [post action prediction](../src/Runner.Rattle/github_protocol/dap_predict/README.md), [threads and stack frames](../src/Runner.Rattle/github_protocol/dap_stack/README.md), [display names](../src/Runner.Rattle/github_protocol/dap_names/README.md) |
| Host and settings | [Hosted inference and registry access](../src/Runner.Rattle/github_protocol/hosting/README.md), [settings and nested declarations](../src/Runner.Rattle/github_protocol/nested_fields/README.md), [connectivity telemetry](../src/Runner.Rattle/github_protocol/worker_probes/README.md), [broker socket probes](../src/Runner.Rattle/github_protocol/broker_probe/README.md), [Linux installation values](../src/Runner.Rattle/github_protocol/installation_input/README.md), [proxy environment and addresses](../src/Runner.Rattle/github_protocol/proxy_settings/README.md), [IPv4 bypass exclusion](../src/Runner.Rattle/github_protocol/proxy_octets/README.md), [proxy bypass entry parsing](../src/Runner.Rattle/github_protocol/proxy_entries/README.md), [proxy host and port matching](../src/Runner.Rattle/github_protocol/proxy_match/README.md), [proxy choice on HTTP and WebSocket requests](../src/Runner.Rattle/github_protocol/proxy_route/README.md), [proxy credentials and masking](../src/Runner.Rattle/github_protocol/proxy_credentials/README.md), [diagnostic proxy handling](../src/Runner.Rattle/github_protocol/proxy_diagnostics/README.md), [listener argument tokens](../src/Runner.Rattle/github_protocol/command_tokens/README.md), [command parser history](../src/Runner.Rattle/github_protocol/argument_history/README.md), [interactive and unattended prompts](../src/Runner.Rattle/github_protocol/prompt_values/README.md), [registration option consumption](../src/Runner.Rattle/github_protocol/registration_arguments/README.md), [listener option defaults](../src/Runner.Rattle/github_protocol/registration_defaults/README.md), [runner group projection and selection](../src/Runner.Rattle/github_protocol/registration_groups/README.md), [name lookup and persistence](../src/Runner.Rattle/github_protocol/registration_lookup/README.md), [runner registration retries](../src/Runner.Rattle/github_protocol/registration_attempt/README.md), [registration authorization reply](../src/Runner.Rattle/github_protocol/registration_reply/README.md), [registration write order](../src/Runner.Rattle/github_protocol/registration_save/README.md), [production group selection](../src/Runner.Rattle/github_protocol/registration_pool_policy/README.md), [production replacement guard](../src/Runner.Rattle/github_protocol/registration_write_policy/README.md), [tool-cache precedence](../src/Runner.Rattle/github_protocol/tool_search/README.md), [tool-cache exports](../src/Runner.Rattle/github_protocol/tool_context/README.md), [runner context order and values](../src/Runner.Rattle/github_protocol/runner_fields/README.md), [broker probe connection and final close](../src/Runner.Rattle/github_protocol/probe_link/README.md), [GitHub context assembly](../src/Runner.Rattle/github_protocol/github_seed/README.md), [enterprise URL selection](../src/Runner.Rattle/github_protocol/enterprise_gate/README.md), [three enterprise URL writes](../src/Runner.Rattle/github_protocol/enterprise_urls/README.md), [proven GitHub seed and enterprise fields](../src/Runner.Rattle/github_protocol/github_setup/README.md) |
| Job interpretation | [Compact tokens and mapping insertion](../src/Runner.Rattle/github_protocol/job_tokens/README.md), [step conditions](../src/Runner.Rattle/github_protocol/job_conditions/README.md), [step and job results](../src/Runner.Rattle/github_protocol/job_outcomes/README.md), [Process exit and capacity](../src/Runner.Rattle/github_protocol/process_policy/README.md), [job process snapshots](../src/Runner.Rattle/github_protocol/orphan_snapshot/README.md), [Linux process environment](../src/Runner.Rattle/github_protocol/orphan_environ/README.md), [fallback process lookup](../src/Runner.Rattle/github_protocol/orphan_ps/README.md), [process cleanup outcomes](../src/Runner.Rattle/github_protocol/orphan_observer/README.md), [native process tracking](../src/Runner.Rattle/github_protocol/tracking_policy/README.md), [job default layers](../src/Runner.Rattle/github_protocol/run_defaults/README.md), [script settings and labels](../src/Runner.Rattle/github_protocol/script_policy/README.md), [initial job members and typed reads](../src/Runner.Rattle/github_protocol/job_dictionary/README.md), [job status before steps and post actions](../src/Runner.Rattle/github_protocol/job_status/README.md) |
| Workspace | [workspace paths](../src/Runner.Rattle/github_protocol/workspace_paths/README.md), [cleanup](../src/Runner.Rattle/github_protocol/workspace_cleanup/README.md), [tracking](../src/Runner.Rattle/github_protocol/workspace_tracking/README.md), [plugin command](../src/Runner.Rattle/github_protocol/workspace_command/README.md), [checkout resolution](../src/Runner.Rattle/github_protocol/workspace_resolution/README.md), [checkout relocation](../src/Runner.Rattle/github_protocol/checkout_move/README.md), [production cleanup rules](../src/Runner.Rattle/github_protocol/workspace_policy/README.md), [work-directory validation](../src/Runner.Rattle/github_protocol/work_access/README.md), [temporary storage and queue shutdown](../src/Runner.Rattle/github_protocol/scratch_lifecycle/README.md), [setup failure and reporting order](../src/Runner.Rattle/github_protocol/setup_storage/README.md) |
| Docker services | [initialization](../src/Runner.Rattle/github_protocol/container_setup/README.md), [direct engine](../src/Runner.Rattle/github_protocol/container_engine/README.md), [container policy composition](../src/Runner.Rattle/github_protocol/container_projection/README.md), [Docker cgroup detection](../src/Runner.Rattle/github_protocol/docker_cgroup/README.md), [Docker version grammar](../src/Runner.Rattle/github_protocol/docker_version/README.md), [Docker probe order](../src/Runner.Rattle/github_protocol/docker_probe/README.md), [user port declarations](../src/Runner.Rattle/github_protocol/docker_bindings/README.md), [Linux port declaration policy](../src/Runner.Rattle/github_protocol/docker_port_policy/README.md) |
| Docker setup and environment | [registry names and credentials](../src/Runner.Rattle/github_protocol/registry_image/README.md), [login and pull retries](../src/Runner.Rattle/github_protocol/registry_pull/README.md), [job mount order](../src/Runner.Rattle/github_protocol/job_mounts/README.md), [proxy and environment fields](../src/Runner.Rattle/github_protocol/job_proxy/README.md), [Docker option escaping](../src/Runner.Rattle/github_protocol/docker_option/README.md), [job path selection](../src/Runner.Rattle/github_protocol/job_alias/README.md), [job volume target isolation](../src/Runner.Rattle/github_protocol/job_volume/README.md), [job step path projection](../src/Runner.Rattle/github_protocol/job_step_paths/README.md), [Docker action environment keys](../src/Runner.Rattle/github_protocol/docker_environment/README.md), [Docker binding policy](../src/Runner.Rattle/github_protocol/docker_entries/README.md), [instance label and cleanup scope](../src/Runner.Rattle/github_protocol/docker_ownership/README.md), [Docker display and network names](../src/Runner.Rattle/github_protocol/docker_names/README.md), [Docker creation output and startup](../src/Runner.Rattle/github_protocol/docker_output/README.md), [Docker volume options](../src/Runner.Rattle/github_protocol/docker_volume/README.md), [Docker environment flags](../src/Runner.Rattle/github_protocol/docker_flags/README.md), [Direct Docker commands](../src/Runner.Rattle/github_protocol/docker_layout/README.md) |
| Docker service reporting | [published port grammar](../src/Runner.Rattle/github_protocol/docker_ports/README.md), [context publication](../src/Runner.Rattle/github_protocol/container_context/README.md), [service readiness](../src/Runner.Rattle/github_protocol/service_health/README.md), [ordered cleanup](../src/Runner.Rattle/github_protocol/container_cleanup/README.md), [template conversion](../src/Runner.Rattle/github_protocol/container_template/README.md), [production service checks](../src/Runner.Rattle/github_protocol/service_policy/README.md), [ordered service values and hook port assignment](../src/Runner.Rattle/github_protocol/service_object/README.md), [lazy job dictionaries and container field order](../src/Runner.Rattle/github_protocol/job_projection/README.md) |
| Step contexts | [output references](../src/Runner.Rattle/github_protocol/step_references/README.md), [expression results](../src/Runner.Rattle/github_protocol/step_results/README.md), [output write order](../src/Runner.Rattle/github_protocol/step_dictionary/README.md), [scope and timing](../src/Runner.Rattle/github_protocol/step_scope/README.md), [completed row](../src/Runner.Rattle/github_protocol/step_publication/README.md), [continuation demand](../src/Runner.Rattle/github_protocol/continue_policy/README.md) |
| Action inputs | [input ordering](../src/Runner.Rattle/github_protocol/action_inputs/README.md), [warnings](../src/Runner.Rattle/github_protocol/input_notices/README.md), [environment export](../src/Runner.Rattle/github_protocol/input_environment/README.md), [production choice](../src/Runner.Rattle/github_protocol/input_policy/README.md), [job container paths](../src/Runner.Rattle/github_protocol/input_paths/README.md), [host paths, template traversal and hashFiles](../src/Runner.Rattle/github_protocol/template_paths/README.md) |
| Composite actions | [nested scopes](../src/Runner.Rattle/github_protocol/composite_scope/README.md), [execution and continuation](../src/Runner.Rattle/github_protocol/composite_execution/README.md), [output processing](../src/Runner.Rattle/github_protocol/composite_outputs/README.md), [Linux environment](../src/Runner.Rattle/github_protocol/composite_environment/README.md), [cleanup order](../src/Runner.Rattle/github_protocol/composite_post/README.md), [cancellation](../src/Runner.Rattle/github_protocol/composite_cancellation/README.md), [Composite marker property encoding](../src/Runner.Rattle/github_protocol/marker_property/README.md), [Composite display names](../src/Runner.Rattle/github_protocol/marker_display/README.md), [Composite marker end status](../src/Runner.Rattle/github_protocol/marker_result/README.md), [Composite marker record bytes](../src/Runner.Rattle/github_protocol/marker_wire/README.md), [Marker escaping and scalar widths](../src/Runner.Rattle/github_protocol/marker_limits/README.md), [Generated context name units](../src/Runner.Rattle/github_protocol/context_segment/README.md), [Explicit ID reservation](../src/Runner.Rattle/github_protocol/context_ids/README.md), [Sources for generated IDs](../src/Runner.Rattle/github_protocol/context_source/README.md), [Distinct name suffixes](../src/Runner.Rattle/github_protocol/context_candidate/README.md), [Generated ID collision search](../src/Runner.Rattle/github_protocol/context_search/README.md) |
| Worker templates | [Worker template types](../src/Runner.Rattle/github_protocol/template_nodes/README.md), [template entry points](../src/Runner.Rattle/github_protocol/template_methods/README.md), [named template properties](../src/Runner.Rattle/github_protocol/template_fields/README.md), [template contexts](../src/Runner.Rattle/github_protocol/template_requirements/README.md), [expression availability](../src/Runner.Rattle/github_protocol/template_scope/README.md), [ordinal property lookup](../src/Runner.Rattle/github_protocol/template_properties/README.md), [mapping alternatives](../src/Runner.Rattle/github_protocol/template_candidates/README.md), [mapping dispatch](../src/Runner.Rattle/github_protocol/template_mapping/README.md), [required and ambiguous keys](../src/Runner.Rattle/github_protocol/template_closure/README.md), [Template sequence and mapping positions](../src/Runner.Rattle/github_protocol/template_cursor/README.md), [Template reader events and output charges](../src/Runner.Rattle/github_protocol/template_reader/README.md), [Template cursor movement and explicit skips](../src/Runner.Rattle/github_protocol/template_motion/README.md), [When template expressions expand](../src/Runner.Rattle/github_protocol/template_expansion/README.md), [Expression result conversion](../src/Runner.Rattle/github_protocol/template_result/README.md), [Basic expressions by position](../src/Runner.Rattle/github_protocol/template_basic/README.md), [Sequence item expansion and sibling order](../src/Runner.Rattle/github_protocol/template_items/README.md), [Insertion expansion and charge ownership](../src/Runner.Rattle/github_protocol/template_splice/README.md), [Returning from template expansion](../src/Runner.Rattle/github_protocol/template_return/README.md), [Template reader budgets and exact refunds](../src/Runner.Rattle/github_protocol/template_budget/README.md), [Checked byte cost of a decoded token](../src/Runner.Rattle/github_protocol/template_size/README.md), [Linux sequence projection](../src/Runner.Rattle/github_protocol/template_projection/README.md), [Source file IDs and publication into the job](../src/Runner.Rattle/github_protocol/template_files/README.md), [Template locations and pre-mask exception handling](../src/Runner.Rattle/github_protocol/template_location/README.md), [Delimiters inside template strings](../src/Runner.Rattle/github_protocol/template_delimiter/README.md), [Single quoted expression conversion in templates](../src/Runner.Rattle/github_protocol/template_literal/README.md), [Insert directive spelling and whole-scalar placement](../src/Runner.Rattle/github_protocol/template_directive/README.md), [Escaped literal width within a generated format expression](../src/Runner.Rattle/github_protocol/interpolation_literal/README.md), [Arguments, width and depth of the synthesized format call](../src/Runner.Rattle/github_protocol/interpolation_slot/README.md), [Native interpolation decisions and the trailing literal budget](../src/Runner.Rattle/github_protocol/interpolation_policy/README.md), [Whole generated template, dispatch and deferred parsing](../src/Runner.Rattle/github_protocol/interpolation_source/README.md), [String-only defaults versus arguments in mixed expressions](../src/Runner.Rattle/github_protocol/interpolation_value/README.md), [Template token conversion](../src/Runner.Rattle/github_protocol/shadow_token/README.md), [Comparison context transfer](../src/Runner.Rattle/github_protocol/shadow_context/README.md), [Dictionary index construction](../src/Runner.Rattle/github_protocol/shadow_index/README.md), [Fresh and retained dictionary indices](../src/Runner.Rattle/github_protocol/shadow_probe/README.md), [Concrete spelling collisions](../src/Runner.Rattle/github_protocol/shadow_pair/README.md), [Comparison function lists](../src/Runner.Rattle/github_protocol/shadow_functions/README.md), [Workflow conversion and comparison](../src/Runner.Rattle/github_protocol/shadow_arguments/README.md), [Scalar result comparisons](../src/Runner.Rattle/github_protocol/shadow_scalar/README.md), [Dictionary result comparisons](../src/Runner.Rattle/github_protocol/shadow_dictionary/README.md), [Ordered list comparisons](../src/Runner.Rattle/github_protocol/shadow_list/README.md), [Container comparison order](../src/Runner.Rattle/github_protocol/shadow_container/README.md), [Service list comparisons](../src/Runner.Rattle/github_protocol/shadow_services/README.md), [Result comparison by method](../src/Runner.Rattle/github_protocol/shadow_method/README.md), [Action comparison conversions](../src/Runner.Rattle/github_protocol/manifest_bridge/README.md), [Composite child conversion and comparison](../src/Runner.Rattle/github_protocol/manifest_children/README.md), [Action definition reconstruction](../src/Runner.Rattle/github_protocol/manifest_rebuild/README.md), [Action return value comparisons](../src/Runner.Rattle/github_protocol/manifest_result/README.md), [Action comparison dispatch and suppression](../src/Runner.Rattle/github_protocol/manifest_observer/README.md), [Template trace and validation routing](../src/Runner.Rattle/github_protocol/trace_sink/README.md), [Core expression trace events](../src/Runner.Rattle/github_protocol/trace_events/README.md), [Condition history and skipped step result codes](../src/Runner.Rattle/github_protocol/trace_buffer/README.md), [Result code precedence through completion](../src/Runner.Rattle/github_protocol/trace_code/README.md), [Supplying timeline result codes](../src/Runner.Rattle/github_protocol/trace_delivery/README.md) |
| Expressions | [Function lookup](../src/Runner.Rattle/github_protocol/expression_calls/README.md), [call arity and error order](../src/Runner.Rattle/github_protocol/expression_limits/README.md), [lazy operands](../src/Runner.Rattle/github_protocol/expression_order/README.md), [expression tree depth](../src/Runner.Rattle/github_protocol/expression_tree/README.md), [hashFiles arguments](../src/Runner.Rattle/github_protocol/expression_files/README.md), [dictionary comparison](../src/Runner.Rattle/github_protocol/expression_dictionary/README.md), [Lexical predecessor lists](../src/Runner.Rattle/github_protocol/lex_order/README.md), [Delimiter and comma scope](../src/Runner.Rattle/github_protocol/lex_nesting/README.md), [Expression token boundaries](../src/Runner.Rattle/github_protocol/lex_scan/README.md), [Operators and token extent](../src/Runner.Rattle/github_protocol/lex_operator/README.md), [Single-quoted expression strings](../src/Runner.Rattle/github_protocol/lex_quote/README.md), [Reserved expression words](../src/Runner.Rattle/github_protocol/lex_words/README.md), [Ordinary signed numeric candidates](../src/Runner.Rattle/github_protocol/lex_decimal/README.md), [SDK numeric conversion decisions](../src/Runner.Rattle/github_protocol/lex_number/README.md), [Expression endings and grouped lookups](../src/Runner.Rattle/github_protocol/lex_finish/README.md), [Expression whitespace before function calls](../src/Runner.Rattle/github_protocol/lex_lookahead/README.md), [Combining lexical selection with predecessor checks](../src/Runner.Rattle/github_protocol/lex_admission/README.md), [Operator precedence and associativity](../src/Runner.Rattle/github_protocol/lex_precedence/README.md), [Expression operator stack reductions](../src/Runner.Rattle/github_protocol/lex_reduce/README.md), [Matching call markers and restoring parameter order](../src/Runner.Rattle/github_protocol/lex_arguments/README.md), [Logical node flattening and operand order](../src/Runner.Rattle/github_protocol/lex_children/README.md), [Expression node construction](../src/Runner.Rattle/github_protocol/lex_nodes/README.md), [Operand stack at a parser reduction](../src/Runner.Rattle/github_protocol/lex_flush/README.md), [Linux lexer character classification](../src/Runner.Rattle/github_protocol/lex_characters/README.md), [Whole-input lookahead and radix checks](../src/Runner.Rattle/github_protocol/lex_projection/README.md), [Linux identifier and literal classification](../src/Runner.Rattle/github_protocol/lex_identifier/README.md), [Access after a primary expression](../src/Runner.Rattle/github_protocol/lex_primary/README.md), [Reader selection for fromJSON](../src/Runner.Rattle/github_protocol/json_reader/README.md), [Type and depth in classic and strict JSON](../src/Runner.Rattle/github_protocol/json_tree/README.md), [Ordered property assignment in the expression readers](../src/Runner.Rattle/github_protocol/json_binding/README.md), [Order after exact and case-insensitive writes](../src/Runner.Rattle/github_protocol/json_object/README.md), [Member and wildcard results after fromJSON](../src/Runner.Rattle/github_protocol/json_lookup/README.md), [Linux fromJSON member keys and ordinary lookup](../src/Runner.Rattle/github_protocol/json_member/README.md), [Coercion order and its fixed point](../src/Runner.Rattle/github_protocol/comparison_coercion/README.md), [Reference equality and logical selection](../src/Runner.Rattle/github_protocol/comparison_identity/README.md), [NaN and numeric comparisons with null or Boolean operands](../src/Runner.Rattle/github_protocol/comparison_number/README.md), [Comparison operator dispatch and unordered values](../src/Runner.Rattle/github_protocol/comparison_operator/README.md), [Cross-kind and same-kind comparison results](../src/Runner.Rattle/github_protocol/comparison_result/README.md), [Computed index demand and array bounds](../src/Runner.Rattle/github_protocol/index_demand/README.md), [Candidate paths through filtered arrays](../src/Runner.Rattle/github_protocol/filter_path/README.md), [Array membership, prefix sufficiency and primitive search](../src/Runner.Rattle/github_protocol/array_contains/README.md), [Linux collection paths and projected membership](../src/Runner.Rattle/github_protocol/collection_path/README.md), [Lazy evaluation of the bracket operand](../src/Runner.Rattle/github_protocol/index_binding/README.md), [Demand across compound expression lookups](../src/Runner.Rattle/github_protocol/index_chain/README.md), [JSON escaping and UTF-16 fragment sizes](../src/Runner.Rattle/github_protocol/json_escaping/README.md), [JSON value prefixes and collection delimiters](../src/Runner.Rattle/github_protocol/json_layout/README.md), [Scalar output and collection dispatch in toJSON](../src/Runner.Rattle/github_protocol/json_leaf/README.md), [Per-fragment accounting in toJSON](../src/Runner.Rattle/github_protocol/json_fragments/README.md), [Combined JSON key and string-value accounting](../src/Runner.Rattle/github_protocol/json_encoding/README.md), [Traversal between expression JSON writes](../src/Runner.Rattle/github_protocol/json_walk/README.md), [Finite decimal width and negative zero by conversion path](../src/Runner.Rattle/github_protocol/expression_decimal/README.md) |
| Format expressions | [Parse and evaluation order](../src/Runner.Rattle/github_protocol/expression_format/README.md), [format selectors](../src/Runner.Rattle/github_protocol/format_policy/README.md), [format grammar](../src/Runner.Rattle/github_protocol/format_scan/README.md), [format literals](../src/Runner.Rattle/github_protocol/format_literals/README.md), [argument reads and charges](../src/Runner.Rattle/github_protocol/format_render/README.md) |
| Background steps | [Background control records](../src/Runner.Rattle/github_protocol/background_plan/README.md), [Wait and cancellation](../src/Runner.Rattle/github_protocol/background_run/README.md), [Background fields](../src/Runner.Rattle/github_protocol/background_wire/README.md), [Linux background results](../src/Runner.Rattle/github_protocol/background_policy/README.md), [Background histories](../src/Runner.Rattle/github_protocol/background_history/README.md), [Coordinator output](../src/Runner.Rattle/github_protocol/background_messages/README.md), [background environment](../src/Runner.Rattle/github_protocol/environment_buffer/README.md) |
| Serializer details | [Enum values](../src/Runner.Rattle/github_protocol/enum_values/README.md), [debugger fields](../src/Runner.Rattle/github_protocol/dap_fields/README.md), [callbacks and temporary buffers](../src/Runner.Rattle/github_protocol/serializer_state/README.md), [service values and event dispatch](../src/Runner.Rattle/github_protocol/sdk_converters/README.md), [dynamic dictionary keys](../src/Runner.Rattle/github_protocol/wire_names/README.md) |
| Specialized SDK values | [artifact type selection](../src/Runner.Rattle/github_protocol/artifact_types/README.md), [property bounds](../src/Runner.Rattle/github_protocol/property_values/README.md), [typed property wrappers](../src/Runner.Rattle/github_protocol/property_items/README.md), [SDK scalar conversions](../src/Runner.Rattle/github_protocol/sdk_scalars/README.md) |
| Configure and authenticate | [Registration and removal](../src/Runner.Rattle/github_protocol/registration/README.md), [request dictionaries and labels](../src/Runner.Rattle/github_protocol/registration_forms/README.md), [OAuth](../src/Runner.Rattle/github_protocol/oauth/README.md), [User-Agent identity](../src/Runner.Rattle/github_protocol/identity/README.md), [VSS agent request selection](../src/Runner.Rattle/github_protocol/agent_requests/README.md), [VSS agent body](../src/Runner.Rattle/github_protocol/agent_body/README.md), [agent property and link conversion](../src/Runner.Rattle/github_protocol/agent_maps/README.md), [claim comparison](../src/Runner.Rattle/github_protocol/migration_claims/README.md), [migration checker](../src/Runner.Rattle/github_protocol/migration_probe/README.md), [Session OAuth error precedence](../src/Runner.Rattle/github_protocol/oauth_diagnostic/README.md), [Credential validation and migration order](../src/Runner.Rattle/github_protocol/validation_route/README.md), [Validation exceptions and listener retries](../src/Runner.Rattle/github_protocol/validation_result/README.md) |
| VSS calls | [Method signatures](../src/Runner.Rattle/github_protocol/vss_shape/README.md), [caller arguments and credentials](../src/Runner.Rattle/github_protocol/vss_client/README.md), [verb shortcuts and synchronous exceptions](../src/Runner.Rattle/github_protocol/sdk_verbs/README.md), [response ownership and streaming](../src/Runner.Rattle/github_protocol/sdk_forward/README.md), [credential prompts and initial discovery](../src/Runner.Rattle/github_protocol/sdk_connect/README.md), [service forwarding](../src/Runner.Rattle/github_protocol/server_forward/README.md), [service client initialization](../src/Runner.Rattle/github_protocol/server_activation/README.md), [service lifetime](../src/Runner.Rattle/github_protocol/service_lifetime/README.md) |
| VSS objects | [Queue fields](../src/Runner.Rattle/github_protocol/queue_fields/README.md), [timeline fields](../src/Runner.Rattle/github_protocol/timeline_fields/README.md), [discovery fields](../src/Runner.Rattle/github_protocol/discovery_fields/README.md), [negotiated API headers](../src/Runner.Rattle/github_protocol/api_version/README.md) |
| Responses and errors | [Exception keys and names](../src/Runner.Rattle/github_protocol/exception_keys/README.md), [Exception name resolution](../src/Runner.Rattle/github_protocol/exception_names/README.md), [Nested exception construction](../src/Runner.Rattle/github_protocol/exception_unwrap/README.md), [legacy completion exceptions](../src/Runner.Rattle/github_protocol/completion_types/README.md), [completion error envelopes](../src/Runner.Rattle/github_protocol/completion_envelope/README.md) |
| HTTP readers | [Response readers](../src/Runner.Rattle/github_protocol/sdk_content/README.md), [Readers for all 32 methods](../src/Runner.Rattle/github_protocol/vss_reader/README.md), [Failure precedence](../src/Runner.Rattle/github_protocol/vss_failure/README.md), [Broker and Run Service readers](../src/Runner.Rattle/github_protocol/raw_reader/README.md), [Service error decoding](../src/Runner.Rattle/github_protocol/service_error/README.md), [Launch and Results readers](../src/Runner.Rattle/github_protocol/direct_reader/README.md), [raw body eligibility and agreement](../src/Runner.Rattle/github_protocol/raw_entity/README.md), [broker and Run Service consumption](../src/Runner.Rattle/github_protocol/raw_consumers/README.md), [raw send and result construction](../src/Runner.Rattle/github_protocol/sdk_raw_send/README.md), [request buffering and credential checks](../src/Runner.Rattle/github_protocol/sdk_buffer/README.md), [client options and response dispatch](../src/Runner.Rattle/github_protocol/sdk_invoker/README.md), [settings and buffer copies](../src/Runner.Rattle/github_protocol/handler_buffers/README.md) |
| Production policy checks | [Listener and Results](../src/Runner.Rattle/github_protocol/controller/README.md), [legacy job requests](../src/Runner.Rattle/github_protocol/queue_patch/README.md), [job credentials and resources](../src/Runner.Rattle/github_protocol/job_access/README.md), [Visible SDK exceptions](../src/Runner.Rattle/github_protocol/exception_policy/README.md), [Config refresh selection](../src/Runner.Rattle/github_protocol/refresh_policy/README.md), [HTTP status, route and resend decisions](../src/Runner.Rattle/github_protocol/http_policy/README.md) |
| Request construction | [Direct routes](../src/Runner.Rattle/github_protocol/routes/README.md), [VSS resource IDs](../src/Runner.Rattle/github_protocol/locations/README.md), [connection data](../src/Runner.Rattle/github_protocol/exchange/README.md), [headers](../src/Runner.Rattle/github_protocol/headers/README.md), [HTTP retries](../src/Runner.Rattle/github_protocol/transport/README.md), [Linux transport input](../src/Runner.Rattle/github_protocol/transport_input/README.md), [credential selection by operation](../src/Runner.Rattle/github_protocol/direct_auth/README.md), [one plan per direct operation](../src/Runner.Rattle/github_protocol/direct_request/README.md), [Service areas of the eight runner clients](../src/Runner.Rattle/github_protocol/client_area/README.md), [Client type resolution and per-connection keys](../src/Runner.Rattle/github_protocol/client_types/README.md), [Concurrent lookup, cache publication and retry](../src/Runner.Rattle/github_protocol/client_loading/README.md), [Immediate and queued SDK lock delivery](../src/Runner.Rattle/github_protocol/client_wait/README.md), [SDK disconnect and exceptional disposal](../src/Runner.Rattle/github_protocol/client_dispose/README.md), [SDK activation, discovery and publication](../src/Runner.Rattle/github_protocol/client_activation/README.md), [one-time handler setup](../src/Runner.Rattle/github_protocol/handler_setup/README.md), [handler cancellation and deadlines](../src/Runner.Rattle/github_protocol/handler_deadline/README.md), [proxy credential isolation](../src/Runner.Rattle/github_protocol/handler_proxy/README.md), [request settings markers](../src/Runner.Rattle/github_protocol/handler_options/README.md), [defaults and factory overrides](../src/Runner.Rattle/github_protocol/handler_factory/README.md), [ordered language preferences](../src/Runner.Rattle/github_protocol/handler_locales/README.md), [user-agent composition](../src/Runner.Rattle/github_protocol/handler_products/README.md) |
| Retry policies | [Retryable responses and exceptions](../src/Runner.Rattle/github_protocol/sdk_network/README.md), [send budgets and delays](../src/Runner.Rattle/github_protocol/sdk_retries/README.md), [priority-adjusted retries](../src/Runner.Rattle/github_protocol/request_priority/README.md), [last completion delay](../src/Runner.Rattle/github_protocol/queue_retry/README.md), [completion wait equality](../src/Runner.Rattle/github_protocol/completion_control/README.md) |
| Service discovery | [Provider caches and root lookup](../src/Runner.Rattle/github_protocol/providers/README.md), [service discovery and negative cache](../src/Runner.Rattle/github_protocol/definition_cache/README.md), [resource catalog](../src/Runner.Rattle/github_protocol/resource_catalog/README.md), [URI joins](../src/Runner.Rattle/github_protocol/uri_edges/README.md), [service addresses](../src/Runner.Rattle/github_protocol/access_mappings/README.md), [runner connections](../src/Runner.Rattle/github_protocol/runner_connect/README.md), [channel refresh](../src/Runner.Rattle/github_protocol/runner_channels/README.md), [VSS identity continuity and descriptor aliases](../src/Runner.Rattle/github_protocol/server_descriptor/README.md), [Server map, owner defaults and cache partitioning](../src/Runner.Rattle/github_protocol/server_map/README.md), [Server map publication and persistence failures](../src/Runner.Rattle/github_protocol/server_write/README.md), [Connection rechecks and instance lookup](../src/Runner.Rattle/github_protocol/server_lookup/README.md), [Connection refresh, faults and reply ownership](../src/Runner.Rattle/github_protocol/server_reply/README.md), [Opening service and server XML caches](../src/Runner.Rattle/github_protocol/cache_access/README.md), [Choosing cache retry and recovery actions](../src/Runner.Rattle/github_protocol/cache_failure/README.md), [Loading service mappings under the write lock](../src/Runner.Rattle/github_protocol/cache_load/README.md), [Probing the surviving cache entries](../src/Runner.Rattle/github_protocol/cache_probe/README.md), [Distinguishing absent XML fields from failed conversions](../src/Runner.Rattle/github_protocol/cache_header/README.md), [Checking cached access and service mapping rows](../src/Runner.Rattle/github_protocol/cache_mapping/README.md), [Checking service definitions before URI resolution](../src/Runner.Rattle/github_protocol/cache_definition/README.md) |
| Request URLs | [Query escaping](../src/Runner.Rattle/github_protocol/query_codec/README.md), [VSS query arguments](../src/Runner.Rattle/github_protocol/query_fields/README.md), [Connection document GET](../src/Runner.Rattle/github_protocol/connection_request/README.md), [Route dictionary](../src/Runner.Rattle/github_protocol/route_keys/README.md), [Template substitution](../src/Runner.Rattle/github_protocol/route_template/README.md), [Per-operation route arguments](../src/Runner.Rattle/github_protocol/vss_path/README.md), [Dispatch plan and headers](../src/Runner.Rattle/github_protocol/vss_request/README.md) |
| Artifact transfer | [Download attempts](../src/Runner.Rattle/github_protocol/file_download/README.md), [PUT body and replay](../src/Runner.Rattle/github_protocol/file_upload/README.md), [Upload retry lists and association](../src/Runner.Rattle/github_protocol/upload_attempts/README.md), [plugin workspace lookup](../src/Runner.Rattle/github_protocol/artifact_path/README.md), [Upload prefix and UTF-16 cut](../src/Runner.Rattle/github_protocol/upload_prefix/README.md), [Upload event and request paths](../src/Runner.Rattle/github_protocol/upload_item/README.md), [Transfer launch and ordered joins](../src/Runner.Rattle/github_protocol/transfer_batch/README.md), [Transfer progress and trace lookup](../src/Runner.Rattle/github_protocol/transfer_events/README.md), [Progress reporting cadence](../src/Runner.Rattle/github_protocol/transfer_monitor/README.md), [Negotiating file-container compression](../src/Runner.Rattle/github_protocol/upload_catalog/README.md), [Upload overload ordering and gzip staging](../src/Runner.Rattle/github_protocol/upload_entry/README.md), [From discovered version to PUT bytes](../src/Runner.Rattle/github_protocol/upload_transfer/README.md) |
| Listen and restart | [Session decisions](../src/Runner.Rattle/github_protocol/sessions/README.md), [message envelope](../src/Runner.Rattle/github_protocol/handshake/README.md), [listener lifetime](../src/Runner.Rattle/github_protocol/lifecycle/README.md), [self-update and refresh](../src/Runner.Rattle/github_protocol/updates/README.md), [Session identity and cleanup errors](../src/Runner.Rattle/github_protocol/session_request/README.md), [migration sender](../src/Runner.Rattle/github_protocol/migration_sender/README.md), [migration event queue](../src/Runner.Rattle/github_protocol/migration_queue/README.md), [legacy version segments](../src/Runner.Rattle/github_protocol/update_segments/README.md), [package eligibility](../src/Runner.Rattle/github_protocol/update_versions/README.md), [package attempts](../src/Runner.Rattle/github_protocol/update_attempt/README.md), [update progress](../src/Runner.Rattle/github_protocol/update_stages/README.md), [update notices](../src/Runner.Rattle/github_protocol/update_notice/README.md), [update-state query](../src/Runner.Rattle/github_protocol/update_sender/README.md), [package catalog](../src/Runner.Rattle/github_protocol/update_catalog/README.md), [update-disabled advice](../src/Runner.Rattle/github_protocol/update_advice/README.md), [update archive](../src/Runner.Rattle/github_protocol/update_archive/README.md), [updater launch](../src/Runner.Rattle/github_protocol/update_install/README.md), [updater trace](../src/Runner.Rattle/github_protocol/update_trace/README.md), [progress batches](../src/Runner.Rattle/github_protocol/update_events/README.md), [debug update path](../src/Runner.Rattle/github_protocol/update_mock/README.md), [listener token refresh](../src/Runner.Rattle/github_protocol/listener_refresh/README.md), [broker credential changes](../src/Runner.Rattle/github_protocol/broker_rotation/README.md) |
| Acquire and dispatch | [Assignment](../src/Runner.Rattle/github_protocol/assignment/README.md), [job ownership](../src/Runner.Rattle/github_protocol/jobs/README.md), [endpoint binding](../src/Runner.Rattle/github_protocol/bindings/README.md), [renewal and cancellation](../src/Runner.Rattle/github_protocol/leases/README.md), [production policy composition](../src/Runner.Rattle/github_protocol/flow/README.md), [worker handoff](../src/Runner.Rattle/github_protocol/handoff/README.md), [renewal replies](../src/Runner.Rattle/github_protocol/renewal_reply/README.md), [renewal connection recovery](../src/Runner.Rattle/github_protocol/renewal_channel/README.md), [production lease timing](../src/Runner.Rattle/github_protocol/lease_policy/README.md), [renewal join before finish](../src/Runner.Rattle/github_protocol/lease_join/README.md), [pool renewal reader](../src/Runner.Rattle/github_protocol/lease_reader/README.md), [legacy renewal faults](../src/Runner.Rattle/github_protocol/lease_fault/README.md), [one lease observation](../src/Runner.Rattle/github_protocol/lease_advance/README.md), [at most one startup release](../src/Runner.Rattle/github_protocol/lease_history/README.md), [timeout and release effects](../src/Runner.Rattle/github_protocol/lease_effects/README.md) |
| Dispatch and cancellation | [dispatcher ownership](../src/Runner.Rattle/github_protocol/dispatch_registry/README.md), [cancellation messages](../src/Runner.Rattle/github_protocol/dispatch_cancel/README.md), [joining a dispatch](../src/Runner.Rattle/github_protocol/dispatch_join/README.md), [starting a worker](../src/Runner.Rattle/github_protocol/dispatch_start/README.md), [kill and log recovery](../src/Runner.Rattle/github_protocol/dispatch_watchdog/README.md), [reserved agent name](../src/Runner.Rattle/github_protocol/renew_name/README.md), [listener signals](../src/Runner.Rattle/github_protocol/listener_signals/README.md), [shutdown delivery](../src/Runner.Rattle/github_protocol/shutdown_delivery/README.md), [root shutdown results](../src/Runner.Rattle/github_protocol/shutdown_steps/README.md), [Linux renewal name update](../src/Runner.Rattle/github_protocol/renewal_policy/README.md), [Linux signal escalation](../src/Runner.Rattle/github_protocol/process_signals/README.md), [subprocess stream completion](../src/Runner.Rattle/github_protocol/process_readers/README.md), [final subprocess output and exit](../src/Runner.Rattle/github_protocol/process_exit/README.md), [subprocess standard input](../src/Runner.Rattle/github_protocol/process_input/README.md), [process startup and Linux priority](../src/Runner.Rattle/github_protocol/process_start/README.md), [caller-specific process policies](../src/Runner.Rattle/github_protocol/process_callers/README.md), [ordinary step results](../src/Runner.Rattle/github_protocol/process_steps/README.md), [Linux signal windows](../src/Runner.Rattle/github_protocol/signal_policy/README.md), [log recovery admission](../src/Runner.Rattle/github_protocol/recovery_gate/README.md), [recovered page names](../src/Runner.Rattle/github_protocol/recovery_files/README.md), [recovery upload order](../src/Runner.Rattle/github_protocol/recovery_upload/README.md), [recovery requests](../src/Runner.Rattle/github_protocol/recovery_channel/README.md), [recovery eligibility](../src/Runner.Rattle/github_protocol/recovery_policy/README.md), [recovery records](../src/Runner.Rattle/github_protocol/recovery_record/README.md), [interrupted native log pass](../src/Runner.Rattle/github_protocol/recovery_spool/README.md), [Linux pipe word layout](../src/Runner.Rattle/github_protocol/pipe_word/README.md), [Anonymous pipe handles](../src/Runner.Rattle/github_protocol/pipe_endpoints/README.md), [Pipe send and flush order](../src/Runner.Rattle/github_protocol/pipe_sender/README.md), [Channel reads and late cancellation](../src/Runner.Rattle/github_protocol/pipe_reader/README.md), [Reader progress across fragments](../src/Runner.Rattle/github_protocol/pipe_trace/README.md), [Whole pipe frame receipt](../src/Runner.Rattle/github_protocol/pipe_frame/README.md), [Pipe receipt and worker exit](../src/Runner.Rattle/github_protocol/pipe_handshake/README.md), [Pipe cancellation and startup](../src/Runner.Rattle/github_protocol/pipe_wait/README.md), [Local notifier address fields](../src/Runner.Rattle/github_protocol/notifier_address/README.md), [Local notification length and admission](../src/Runner.Rattle/github_protocol/notifier_record/README.md), [Composing partial notifier writes](../src/Runner.Rattle/github_protocol/notifier_stream/README.md), [Local notifier drain and cancellation](../src/Runner.Rattle/github_protocol/notifier_channel/README.md), [Subscribing and releasing the local notifier](../src/Runner.Rattle/github_protocol/notifier_lifetime/README.md), [TCP monitor assignment and teardown](../src/Runner.Rattle/github_protocol/monitor_socket/README.md), [Local monitor eligibility and completion delay](../src/Runner.Rattle/github_protocol/monitor_writes/README.md), [Native and original monitor observations](../src/Runner.Rattle/github_protocol/monitor_pair/README.md) |
| Interpret wire data | [Formatter choices](../src/Runner.Rattle/github_protocol/encoding/README.md), [field presence](../src/Runner.Rattle/github_protocol/fields/README.md), [incoming data](../src/Runner.Rattle/github_protocol/incoming/README.md), [payload converters](../src/Runner.Rattle/github_protocol/payload/README.md), [JSON escapes and depth](../src/Runner.Rattle/github_protocol/json_units/README.md), [Logical operand selection](../src/Runner.Rattle/github_protocol/logical_values/README.md), [Step and reference tag dispatch](../src/Runner.Rattle/github_protocol/type_tags/README.md), [Parser exception comparison](../src/Runner.Rattle/github_protocol/comparison_errors/README.md), [Parser diagnostic rules](../src/Runner.Rattle/github_protocol/comparison_policy/README.md) |
| Resolve and run actions | [Action resolution](../src/Runner.Rattle/github_protocol/actions/README.md), [archive retrieval](../src/Runner.Rattle/github_protocol/archives/README.md), [child capabilities](../src/Runner.Rattle/github_protocol/capabilities/README.md), [built-in Git checkout](../src/Runner.Rattle/github_protocol/checkout/README.md), [artifact plugin](../src/Runner.Rattle/github_protocol/artifacts/README.md), [Linux tar boundaries](../src/Runner.Rattle/github_protocol/tar_boundary/README.md), [Docker fields and hook mounts](../src/Runner.Rattle/github_protocol/container_fields/README.md), [YAML numbers](../src/Runner.Rattle/github_protocol/yaml_numbers/README.md), [YAML literal coercion](../src/Runner.Rattle/github_protocol/yaml_values/README.md), [Manifest field guards](../src/Runner.Rattle/github_protocol/manifest_scalars/README.md), [Hook reply decisions](../src/Runner.Rattle/github_protocol/hook_policy/README.md), [Legacy YAML decisions](../src/Runner.Rattle/github_protocol/manifest_policy/README.md), [Resolution and download telemetry](../src/Runner.Rattle/github_protocol/resolution_events/README.md), [checkout commit words](../src/Runner.Rattle/github_protocol/checkout_hash/README.md), [checkout input precedence](../src/Runner.Rattle/github_protocol/checkout_inputs/README.md), [Git remote selection](../src/Runner.Rattle/github_protocol/checkout_remote/README.md), [pull ref replacement](../src/Runner.Rattle/github_protocol/checkout_pull/README.md), [checkout refspecs](../src/Runner.Rattle/github_protocol/checkout_refs/README.md), [Git CLI argument order](../src/Runner.Rattle/github_protocol/checkout_cli/README.md), [Git environment](../src/Runner.Rattle/github_protocol/checkout_environment/README.md), [Git invocation and retry](../src/Runner.Rattle/github_protocol/checkout_invoker/README.md), [Git credential placement](../src/Runner.Rattle/github_protocol/checkout_headers/README.md), [checkout cleanup state](../src/Runner.Rattle/github_protocol/checkout_state/README.md), [local Git commands](../src/Runner.Rattle/github_protocol/checkout_local/README.md), [repository preparation](../src/Runner.Rattle/github_protocol/checkout_prepare/README.md), [Git failure order](../src/Runner.Rattle/github_protocol/checkout_progress/README.md), [checkout problem matchers](../src/Runner.Rattle/github_protocol/checkout_matcher/README.md), [preparation catch selection](../src/Runner.Rattle/github_protocol/preparation_catches/README.md) |
| Report and finish | [Visible records](../src/Runner.Rattle/github_protocol/publication/README.md), [queue and timeline](../src/Runner.Rattle/github_protocol/reporting/README.md), [live console](../src/Runner.Rattle/github_protocol/console/README.md), [signed uploads](../src/Runner.Rattle/github_protocol/uploads/README.md), [completion and recovery](../src/Runner.Rattle/github_protocol/completion/README.md), [checks and debugger](../src/Runner.Rattle/github_protocol/diagnostics/README.md), [job output keys and retained assignments](../src/Runner.Rattle/github_protocol/output_map/README.md), [completion after shutdown](../src/Runner.Rattle/github_protocol/queue_completion/README.md), [infrastructure fields](../src/Runner.Rattle/github_protocol/infrastructure_fields/README.md) |
| Live console | [Actions and Results feed URLs](../src/Runner.Rattle/github_protocol/feed_url/README.md), [live connection and credentials](../src/Runner.Rattle/github_protocol/feed_open/README.md), [socket retry and whole-batch fallback](../src/Runner.Rattle/github_protocol/feed_delivery/README.md), [live socket close ownership](../src/Runner.Rattle/github_protocol/feed_close/README.md), [production fallback, retirement and URL offset](../src/Runner.Rattle/github_protocol/feed_policy/README.md) |
| Timeline and shutdown | [timeline field policies](../src/Runner.Rattle/github_protocol/record_modes/README.md), [merged record histories](../src/Runner.Rattle/github_protocol/record_replay/README.md), [timeline delivery and detail registration](../src/Runner.Rattle/github_protocol/timeline_pass/README.md), [main timeline retries and shutdown](../src/Runner.Rattle/github_protocol/timeline_trace/README.md), [queue shutdown order](../src/Runner.Rattle/github_protocol/queue_shutdown/README.md), [detail snapshots and completion](../src/Runner.Rattle/github_protocol/timeline_detail/README.md), [worker progress updates](../src/Runner.Rattle/github_protocol/timeline_progress/README.md), [admission to the four worker queues](../src/Runner.Rattle/github_protocol/queue_admission/README.md), [queue startup and consumer order](../src/Runner.Rattle/github_protocol/queue_start/README.md), [Delay between dequeue passes](../src/Runner.Rattle/github_protocol/dequeue_clock/README.md), [Queue prefixes before retries and grouping](../src/Runner.Rattle/github_protocol/dequeue_pass/README.md) |
| Worker reporting | [worker crash observations](../src/Runner.Rattle/github_protocol/crash_capture/README.md), [direct listener repair and Results warnings](../src/Runner.Rattle/github_protocol/crash_patch/README.md), [throttling headers](../src/Runner.Rattle/github_protocol/throttle_headers/README.md), [throttling warnings](../src/Runner.Rattle/github_protocol/throttle_warning/README.md), [Results step group order](../src/Runner.Rattle/github_protocol/results_groups/README.md), [forwarding and batch failure](../src/Runner.Rattle/github_protocol/results_batch/README.md), [Results delivery and acknowledgements](../src/Runner.Rattle/github_protocol/results_delivery/README.md), [mixed Results history](../src/Runner.Rattle/github_protocol/results_history/README.md), [Runner identity at setup](../src/Runner.Rattle/github_protocol/setup_banner/README.md), [Setup repository and proxy notices](../src/Runner.Rattle/github_protocol/setup_details/README.md), [Setup log groups](../src/Runner.Rattle/github_protocol/setup_groups/README.md), [Workflow display and setup failure](../src/Runner.Rattle/github_protocol/workflow_display/README.md), [Low disk space warning](../src/Runner.Rattle/github_protocol/disk_warning/README.md), [Workflow input admission](../src/Runner.Rattle/github_protocol/workflow_admission/README.md), [action preparation issues](../src/Runner.Rattle/github_protocol/preparation_issues/README.md), [collector and annotation gates](../src/Runner.Rattle/github_protocol/preparation_owner/README.md), [infrastructure category history](../src/Runner.Rattle/github_protocol/issue_history/README.md), [production category decisions](../src/Runner.Rattle/github_protocol/preparation_policy/README.md), [retention on owner replay](../src/Runner.Rattle/github_protocol/issue_replay/README.md), [issue logs and coordinates](../src/Runner.Rattle/github_protocol/issue_logging/README.md), [masked issue prefix](../src/Runner.Rattle/github_protocol/issue_prefix/README.md), [category selection across records](../src/Runner.Rattle/github_protocol/issue_publication/README.md), [bound issue destinations](../src/Runner.Rattle/github_protocol/issue_policy/README.md), [bounded pending collectors](../src/Runner.Rattle/github_protocol/issue_capacity/README.md), [Default action detail groups](../src/Runner.Rattle/github_protocol/action_details/README.md), [First line of a script group](../src/Runner.Rattle/github_protocol/script_title/README.md), [Script body normalization](../src/Runner.Rattle/github_protocol/script_body/README.md), [Script and hook detail groups](../src/Runner.Rattle/github_protocol/script_details/README.md), [Handler preparation and command files](../src/Runner.Rattle/github_protocol/detail_stage/README.md), [Detail writes and their console coordinates](../src/Runner.Rattle/github_protocol/detail_output/README.md) |
| Job telemetry | [Job telemetry](../src/Runner.Rattle/github_protocol/job_telemetry/README.md), [Worker telemetry inputs](../src/Runner.Rattle/github_protocol/telemetry_inputs/README.md), [Connectivity reports](../src/Runner.Rattle/github_protocol/probe_telemetry/README.md), [Telemetry policy bindings](../src/Runner.Rattle/github_protocol/telemetry_policy/README.md), [stop token exposure](../src/Runner.Rattle/github_protocol/telemetry_exposure/README.md) |
| Step telemetry | [step error messages](../src/Runner.Rattle/github_protocol/step_messages/README.md), [step telemetry fields and delivery](../src/Runner.Rattle/github_protocol/step_telemetry/README.md), [step identity before handler overrides](../src/Runner.Rattle/github_protocol/step_origin/README.md), [handler-specific telemetry](../src/Runner.Rattle/github_protocol/step_handlers/README.md), [action metadata on both routes](../src/Runner.Rattle/github_protocol/step_projection/README.md), [shipping step decisions](../src/Runner.Rattle/github_protocol/step_policy/README.md) |
| Action preparation | [batch selection and resolution](../src/Runner.Rattle/github_protocol/resolution_policy/README.md), [action failure classes](../src/Runner.Rattle/github_protocol/action_failures/README.md), [action result messages](../src/Runner.Rattle/github_protocol/action_records/README.md), [extraction errors in download telemetry](../src/Runner.Rattle/github_protocol/archive_layout/README.md), [repository file selection](../src/Runner.Rattle/github_protocol/action_files/README.md), [Dockerfile paths and image cache](../src/Runner.Rattle/github_protocol/action_image/README.md), [container setup by action type](../src/Runner.Rattle/github_protocol/action_setup/README.md), [pull and build grouping](../src/Runner.Rattle/github_protocol/image_groups/README.md), [Docker preparation and inline builds](../src/Runner.Rattle/github_protocol/action_build/README.md), [composite load and child IDs](../src/Runner.Rattle/github_protocol/embedded_load/README.md), [external composite references](../src/Runner.Rattle/github_protocol/uses_repository/README.md), [composite uses forms](../src/Runner.Rattle/github_protocol/uses_reference/README.md), [production action reference decisions](../src/Runner.Rattle/github_protocol/uses_policy/README.md), [external reference validation](../src/Runner.Rattle/github_protocol/uses_split/README.md) |
| Worker files | [Page and block rotation](../src/Runner.Rattle/github_protocol/log_pages/README.md), [file queue dispatch](../src/Runner.Rattle/github_protocol/log_dispatch/README.md), [Step journal and live prefix](../src/Runner.Rattle/github_protocol/stream_delivery/README.md), [Live queue limits](../src/Runner.Rattle/github_protocol/live_queue/README.md), [Monitor and helper fields](../src/Runner.Rattle/github_protocol/record_fields/README.md), [Production console queue](../src/Runner.Rattle/github_protocol/console_policy/README.md), [PATH command order](../src/Runner.Rattle/github_protocol/path_history/README.md), [Linux PATH selection](../src/Runner.Rattle/github_protocol/path_prefix/README.md), [shipping PATH decisions](../src/Runner.Rattle/github_protocol/path_policy/README.md), [Linux executable path](../src/Runner.Rattle/github_protocol/which_path/README.md), [executable lookup](../src/Runner.Rattle/github_protocol/which_lookup/README.md), [generated script bytes](../src/Runner.Rattle/github_protocol/script_text/README.md), [script shell lookup](../src/Runner.Rattle/github_protocol/script_search/README.md), [shell option parsing](../src/Runner.Rattle/github_protocol/script_parse/README.md), [shell templates](../src/Runner.Rattle/github_protocol/script_templates/README.md), [script path formatting](../src/Runner.Rattle/github_protocol/script_format/README.md), [Results dispatch and deletion](../src/Runner.Rattle/github_protocol/results_bridge/README.md), [forwarded Results arguments](../src/Runner.Rattle/github_protocol/results_envelope/README.md) |
| Artifact declarations | [artifact command files](../src/Runner.Rattle/github_protocol/subject_files/README.md), [declaration scanner](../src/Runner.Rattle/github_protocol/subject_scan/README.md), [job-wide declaration history](../src/Runner.Rattle/github_protocol/subject_history/README.md), [declaration URI schemes](../src/Runner.Rattle/github_protocol/subject_scheme/README.md), [OCI subject digests](../src/Runner.Rattle/github_protocol/subject_digest/README.md), [complete declaration routing](../src/Runner.Rattle/github_protocol/subject_lines/README.md), [Linux path translation](../src/Runner.Rattle/github_protocol/subject_mounts/README.md), [host file subjects](../src/Runner.Rattle/github_protocol/subject_paths/README.md), [UTF-16 name order](../src/Runner.Rattle/github_protocol/subject_order/README.md), [next-step list](../src/Runner.Rattle/github_protocol/subject_list/README.md) |
| Image requests | [image version syntax](../src/Runner.Rattle/github_protocol/snapshot_version/README.md), [image conditions](../src/Runner.Rattle/github_protocol/snapshot_condition/README.md), [evaluator comparison](../src/Runner.Rattle/github_protocol/snapshot_compare/README.md), [preflight and hook order](../src/Runner.Rattle/github_protocol/snapshot_preflight/README.md), [request file and notices](../src/Runner.Rattle/github_protocol/snapshot_request/README.md), [step and job result](../src/Runner.Rattle/github_protocol/snapshot_result/README.md) |
| Diagnostic archive | [log selection](../src/Runner.Rattle/github_protocol/diagnostic_files/README.md), [Linux file names](../src/Runner.Rattle/github_protocol/diagnostic_names/README.md), [metadata and child result](../src/Runner.Rattle/github_protocol/diagnostic_metadata/README.md), [queue and storage](../src/Runner.Rattle/github_protocol/diagnostic_queue/README.md), [copy and ZIP order](../src/Runner.Rattle/github_protocol/diagnostic_bundle/README.md), [debug trigger and finalization](../src/Runner.Rattle/github_protocol/diagnostic_run/README.md) |

## Reproduce the checks

Start at the repository root on Linux x64. With the reference commit already
available locally, `python3 -B src/Runner.Rattle/github_protocol/check.py`
uses the Git object database. It disables lazy fetching and ignores replacement
objects. A shallow checkout can instead supply an independently obtained
source tree with `--upstream-root`. The path must contain `src/`. An export
from a Git checkout containing the pinned commit is sufficient.

```bash
set -euo pipefail
pin=55f52e57985ab40b2bce0e5747564787525abaae
reference="$(mktemp -d)"
git archive "$pin" -- src/Runner.Common src/Runner.Listener src/Runner.PluginHost \
  src/Runner.Plugins src/Runner.Sdk src/Runner.Service src/Runner.Worker src/Sdk \
  src/Misc/layoutbin/checkScripts | tar -x -C "$reference"
python3 -B src/Runner.Rattle/github_protocol/check.py --upstream-root "$reference" \
  --require-production-coverage
python3 -B src/Runner.Rattle/github_protocol/test_check.py
```

The check rejects a missing or changed source tree. `--metadata-only` explicitly
skips upstream verification for local structural work. It checks that
each active I/O range overlaps an anchor of its named policy, but only
the full check scans the calls and verifies every line. The production
coverage flag works in either mode
and needs the local runner sources and `tests/proof_inventory.py`.
Omit it when reviewing an intermediate refactor with new unlinked policies.
Neither Python command invokes the prover.
The guard tests also compare the package index and proof, production
and regression counts in this guide with the current source tree.
Run them from a checkout that includes `docs/runner-github-protocol.md`.

Use a bootstrapped toolchain from the [build instructions](runner-rattle.md#build-and-check).
For an isolated protocol run, the following Bash commands use the same module
override and revision input as the runner build. Run from the repository root.

```bash
set -euo pipefail
bazel="${BAZEL:-$(command -v bazelisk || command -v bazel)}"
rattle="${RATTLE_DIR:-$PWD/_downloads/rattle-toolchain-3237c1496/upstream/rattle}"
revision="$(git rev-parse HEAD)"
cd src/Runner.Rattle
options=(-c opt "--override_module=rattle=$rattle" "--repo_env=RUNNER_SOURCE_COMMIT=$revision"
         "--jobs=${RUNNER_BUILD_JOBS:-1}" "--local_resources=memory=${RUNNER_BUILD_MEMORY_MB:-5600}")
"$bazel" build "${options[@]}" //github_protocol/...
python3 -B github_protocol/negative.py "$bazel" "${options[@]}"
```

The mutation check copies a package per control to temporary Bazel packages.
It accepts only a theorem failure for the targeted function's own named
return clauses. A compile error, unrelated proof failure, unexpected success
or missing diagnostic fails the check. The original sources stay untouched.
The check needs writable temporary storage and the same verified toolchain.

### Trace a lease renewal through the proofs

The [completion timer](../src/Runner.Rattle/github_protocol/lease_overlap/README.md)
gives a second way to check that the caller supplies the right state.
A worker sending a completion report at the pin can wait across the
next renewal deadline. A legacy queue finish follows the renewal join.
At the review baseline the [Linux listener](https://github.com/javaDevJT/runner/blob/892b2c978dcd2c6d47f510255e0ad94ea1356ee0/src/Runner.Rattle/src/listener.rt#L587-L635)
renews inside `wait_for_worker` and then calls `service.complete`
after the wait. The renewal loop has ended when reporting begins.

After a successful renewal, [JobDispatcher.cs](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Runner.Listener/JobDispatcher.cs#L756-L777)
waits sixty seconds. The [source map](../src/Runner.Rattle/github_protocol/flow/sources.tsv)
names `next_lease`. Its [`due` contract](../src/Runner.Rattle/github_protocol/flow/src/lib.rt)
requires sixty elapsed seconds, unfinished work and no cancellation.
It calls [`renewal_due`](../src/Runner.Rattle/service_rules/src/lib.rt)
for the interval and adds the two stop conditions.

Consider sixty seconds elapsed on a finished job with no cancellation.
The interval has passed and the model must return false. Replacing the
conjunction between the stop checks with a disjunction allows a renewal.
The `flow` / `next_lease` row in the [mutation table](../src/Runner.Rattle/github_protocol/mutations.tsv)
makes that edit. The violated obligation belongs to the caller. The
interval rule remains true for this input.

When changing timing, inspect both the [broker](../src/Runner.Rattle/src/listener.rt)
and [legacy](../src/Runner.Rattle/src/legacy_listener.rt) callers for the clock,
cancellation signal and transition to a retry delay. The proof starts
with observed elapsed time. Only the caller can supply that observation.

## Change the implementation safely

1. Find the operation in the direct or VSS table and read the source ranges
   in the corresponding package. Identify the caller, credential owner,
   ordering requirement, optional fields and failure behavior.
2. Keep a behavior-preserving refactor inside the implementation and proof
   bodies. Update a mutation's edit if the old expression no longer exists.
   A fast `bazel run //github_protocol/assignment:assignment.dev` with the
   same build options helps during development. Use the full build for the
   verdict.
3. When changing a contract, record the reason and pinned source evidence.
   Review the readable tables and AnTT definitions together. The Python
   guard regenerates the expected VSS, route, member, template and production
   call projections in memory. Add a control that would fail if the old bug
   returned. Give each `ensures` clause a unique name other than `value`,
   which the compiler reserves for an unnamed result.
4. Generate proposed hashes with
   `python3 -B github_protocol/check.py --upstream-root "$reference" --print-lock`
   from `src/Runner.Rattle`. Compare them with `contracts.json` and review the
   underlying diff before adopting changes. Each checksum uses the
   `sha256:` prefix followed by 64 lowercase hexadecimal digits.
   The lock covers the mutation table and the equations that define
   examples and observations in supplemental proofs. For example,
   changing how the reference parser defines success would change the
   meaning of its [equivalence theorem](../src/Runner.Rattle/github_protocol/uses_split/proofs/Lib.antt).
   Both that definition and the theorem signature are locked.
   Implementation bodies, proof tactics and generated loop obligations
   can change without replacing this baseline.
5. Re-run the guard, full proof build and negative controls. For production
   changes also follow [the contribution guide](contribute.md#add-a-verified-decision)
   and test the actual listener at its I/O boundaries. Keep machine-specific
   paths and real credentials out of the model and fixtures.
