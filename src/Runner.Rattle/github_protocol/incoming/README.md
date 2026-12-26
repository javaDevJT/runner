# Incoming GitHub data

This package extends [the field model](../fields/README.md) with 156
members from 38 types. Every named request and response in the
[direct operation table](../routes/routes.tsv) must have a typed field
projection in one of these two packages. The mappings include the
incoming job, action step, service endpoint, runner administration, OAuth,
Launch, connection discovery and inner listener message types.
[Each AnTT key](specs/Lib.antt) has the original declaration next to it.

* The admin JSON uses `default` for the group's default flag and
  `authorization_url` and `legacy_authorization_url` for different endpoints.
  Some members carry both DataMember and JsonProperty. The admin projection
  uses the explicit JSON declarations. Both appear in [the inventory](../members.tsv).
* `mask` and `dependencies` have names distinct from the private backing
  fields. The job's `billingOwnerId` differs from the reference's
  `billing_owner_id`. The field name for the configuration refresh URL is
  `configRefreshURL`. The step carries `displayName` and `displayNameToken`
  separately. Workflow parser types with the same class names do not
  participate in the runner message.
* The scalar default is the one specified for that field. The default for
  `Step.Enabled` is true (Sdk/DTPipelines/Pipelines/Step.cs:55-60).
  `enabled` composes the [payload default](../payload/README.md) with the
  declared field policy. An omitted value decodes as true, and an explicit
  false must survive a write. The endpoint's sharing flag includes a false
  default, while the job's debugger flag omits false.

The projection concerns the JSON contract after object construction,
before escaping. VSS properties use canonical camel casing. Readers can
also accept other casing. An omission policy describes serialization.
Validation of a peer's input is separate. Value conversion, properties
without annotations, container alias rewriting, nested free-form dictionaries
and serializer callbacks are separate concerns. Only the named projections
are covered. Declarations in the inventory can also belong to SDK helpers
and local files.
