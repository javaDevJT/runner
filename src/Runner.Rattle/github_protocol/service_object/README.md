# Service values in expressions

Direct Docker and prepare-job hooks both publish a new dictionary for
each service. The member order is `id`, `ports`, `network`. The ID and
network are strings. A missing hook string reads as the empty string via
StringContextData.Value. This is an expression projection, independent
of the backing field a serializer might access before that read.

[Direct port parsing](../container_context/README.md) updates the entry
keyed by container port with the host port. A hook passes each string key
and nullable value directly to the PortMapping constructor as host and
container port, respectively, then writes that same key and string value
to the expression dictionary. There is no second swap or decimal check.
The first spelling survives when a case-insensitive key matches.

In the [dictionary model](../step_dictionary/README.md) a port row holds
spelling, case class and string value IDs. A service row holds alias
spelling, class and an opaque handle to the whole service value. A new
assignment replaces that value instead of merging old port tables. The
[hook reply](../hook_context/README.md) determines which rows reach this
point. The behavior of the external port command and hook is observed.
