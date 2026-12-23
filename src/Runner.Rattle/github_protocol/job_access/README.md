# Credentials and resources in the shipping policy

[These proofs](src/lib.rt) call five production libraries. Each table row
links to the independent contract for that stage and the policy being checked.

| Reference model | Production policy | Domain |
| --- | --- | --- |
| [OAuth](../oauth/README.md) | [Identity](../../identity_rules/src/lib.rt) | Algorithm selection for a usable key. A new registration defaults to PS256. A restored credential without the flag uses RS256. |
| [Actions](../actions/README.md) and [archives](../archives/README.md) | [Archive](../../archive_rules/src/lib.rt) | Action token precedence, scheme selection, retryable failures, and integer millisecond delays. |
| [Registry login](../capabilities/README.md) | [Registry](../../registry_rules/src/lib.rt) | Compare exact registry hosts without ASCII case distinctions. Preserve even a partial explicit credential. |
| [Child environment](../capabilities/README.md) | [Children](../../child_rules/src/lib.rt) | Which executable handlers receive a service URL and token, OIDC pair, or the cache v2 switch. |
| [Job payload](../payload/README.md) | [Resources](../../resource_rules/src/lib.rt) | Resolve the old container alias and decide when to convert the sidecars. |

The check for a download starts after classifying the codeload destination
and ends at Bearer bytes or the UTF-8 input to Basic encoding. The retry
policy applies on the failure path, with positive attempts counted from one.
It uses the helpful-error Launch variant and the archive status categories.
The Launch V1 decoder and VSS exception paths are specified separately in
[actions](../actions/src/lib.rt). The delay proof starts after any server
hint has been converted into milliseconds. [Archives](../archives/src/lib.rt)
expresses the C# delay windows in ticks before this conversion.

The child rules assume a successfully bound job. A nonempty Pipelines
override replaces only the URL, so the credential remains the job token.
A script receives an OIDC pair if requested, even though it lacks the
service runtime pair. A composite delegates to its child handlers.
An explicit empty services collection suppresses legacy sidecars.
A missing or null token allows them. A missing alias leaves a legacy
job container alone. Each legacy sidecar alias must resolve exactly once.
The first missing or ambiguous match stops the conversion before the
services mapping is assigned (AgentJobRequestMessage.cs:416-439).
The proof takes match counts in iteration
order and assumes successful field conversion for each unique resource.

[Source anchors](sources.tsv) identify the exact branches. The checks
establish the rule outputs. The surrounding parsers, environment assembly,
signing implementation and network calls require separate evidence.
