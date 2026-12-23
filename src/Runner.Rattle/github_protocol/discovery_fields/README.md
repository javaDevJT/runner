# VSS discovery, identity and wrappers

[The field map](src/lib.rt) covers 89 declarations on 14 types, including
both the generic and non-generic collection wrappers. Both expose `value`
and inherit `count`. Service definitions and API resource locations use the
same version field spellings with different presence rules. The name
`typeKey` in a wrapped error is distinct from `typeName`.

The declared default cache lifetime is 3,600 seconds. An explicitly supplied
zero is eligible for serialization. The service status defaults to Active,
whose enum value is one. Assigned, whose value is zero, remains eligible
(ConnectionData.cs:245-257,393, ServiceDefinition.cs:177-180,
Sdk/WebApi/WebApi/Contracts/Location/Constants.cs:24-35). These decisions
precede escaping and numeric or textual rendering.

[The checker](../vss_payload.py) links the [contract](specs/Lib.antt)
to the [original declarations](sources.tsv). The [exchange model](../exchange/README.md)
describes how the runner uses discovery responses.
