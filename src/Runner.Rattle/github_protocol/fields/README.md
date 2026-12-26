# Direct request and response fields

[The model](src/lib.rt) covers 142 declared members on 32 selected types.
[The AnTT definitions](specs/Lib.antt) give the expected field name as UTF-8
bytes, the readable name, the original declaration and the presence rule.
[dto.py](../dto.py) derives the definitions from [members.tsv](../members.tsv)
using a closed list of types. The Rattle implementation groups shared spellings
and selects the omission policy separately.

The key belongs to a specific type. For example, the reference contains
`runner_request_id`, the acknowledgement dictionary uses `runnerRequestId`
and acquisition uses `jobMessageId`. Run Service receives `stepResults`
with nested names such as `external_id` and `completed_log_lines`. The Results
step update has a separate snake-case contract including `change_order`.

| Declared policy | Null | Zero or false | Empty non-null string or list |
| --- | --- | --- | --- |
| Default inclusion | Include | Include | Include |
| Suppress the default of a reference or nullable value | Omit | Include a present scalar | Include |
| Suppress the default of a non-nullable scalar | Outside type | Omit | Outside type |

The default for a GUID is the all-zero value. The default for a nullable
integer is null. [Boundary proofs](proofs/Lib.antt) preserve the difference
between absent and empty outputs, nullable step number zero and default line
zero, and the session flags with different omission policies.

The field model describes the named members after construction. It does
not run a JSON library. Explicit names, VSS camel casing and Results snake
casing are modeled for the selected declarations. Dictionary keys are opaque.
Runtime converters, legacy callbacks and template tags require the separate
[payload](../payload/README.md) rules. Malformed input coercion and Unicode
case mapping in the serializer remain library behavior.
