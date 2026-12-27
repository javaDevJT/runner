# SDK value converters

The [C# source ranges](sources.tsv) identify branches that the field
declarations cannot describe. The proofs operate on decoded values.

* Endpoint readiness defaults to true. The Boolean and integer cases
  use the host's converted Boolean. Of the strings only `0` and
  case-insensitive `false` mean false. Whitespace remains significant.
  The property is written as a Boolean.
* Job events look up the key `Name` without case sensitivity but compare
  its string value exactly. A recognized name wins. With no such name,
  `Request` wins over `Result`. With neither, the existing object remains.
  On write, [ordinary event fields](../timeline_fields/README.md) apply.
* Reference links accept a null dictionary. Each entry needs a nonempty
  key and a single link object, an array or a materialized equivalent.
  The writer emits the underlying dictionary directly.
* Resource properties use an ordinal-ignore-case dictionary of JSON
  tokens. A present object with an uninitialized backing map exposes an
  empty dictionary on access. A [serialization callback](../serializer_state/README.md)
  can first remove an empty properties field from a parent resource.
* A resource name recognizes `$[x]` as an expression and writes it as
  `$[ x ]`. The literal `$[]` is too short to qualify. A longer expression
  whose interior trims to empty is invalid. The supplied interior is the
  observed result of .NET trimming. For valid UTF-8 the nonempty interior
  test between the ASCII delimiters agrees with the UTF-16 length test.

The host supplies JSON token kinds, lookup results, deserialization
outcomes and dictionary key collisions. These contracts cover the
choice of converter branch and value shape. They leave allocation,
transport and the optional validation delegate to the host.
