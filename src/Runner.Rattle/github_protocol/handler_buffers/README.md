# Response buffer settings at the handler

The VSS default constructor sets 512 MiB. The Raw settings class
declares that number in metadata but never assigns the backing field
during construction. A Raw clone also omits the property. Reading
the actual field gives zero in both cases, even if the source object
of the clone had a positive override.

The result distinguishes an out-of-range assignment from a successful
assignment followed by no buffering. The latter is always the case
for the Raw handler's incoming branch. VSS carries the setting through
its copy constructor into the existing [buffer decision](../sdk_buffer/README.md).

These decisions describe handler calls. They impose no limit on the
size an application can read from a streaming response and make no
claim about buffering elsewhere in the HTTP client.
