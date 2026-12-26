# Artifact kind and object selection

The [Pipelines plugin](../artifacts/README.md) creates an Actions Storage
request and casts its response to the matching type. The [object fields](../timeline_fields/README.md)
include `type`, `name`, `containerId` and `size`. Both constructors set
the same `type` value, written as `actions_storage`.

The [reader](src/lib.rt) distinguishes two conversion contexts. The
standalone enum recognizes the integer 1. An object converter choosing
a concrete type first calls `ToString()` on its discriminator. The
string `"1"` is an unknown name. The [proofs](proofs/Lib.antt) also
distinguish a missing property from an explicit null, the response and
request constructors, and an already concrete target from one selected
through a discriminator. The download rule uses the selected object's
name and container ID only when the cast succeeds.

The expansion flags belong to the SDK. This runner omits the optional
query value. The flag fold covers every finite sequence of trimmed
comma elements, rejects an empty element even after a match and ignores
unknown names. The numeric branch uses the host's unsigned parse result
and the signed 32-bit enum bound. The object reader takes resolution,
lookup, text conversion and population results as host observations.
JSON parsing and property population can fail independently.
