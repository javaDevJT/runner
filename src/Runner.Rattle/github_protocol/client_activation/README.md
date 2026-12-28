# Construction and publication

A VSS client service is initialized on the connection after a
parameterless constructor. A raw HTTP client takes its configured
address directly. Public VSS HTTP clients resolve a provider and
self reference before construction. Both public HTTP paths pass
the connection pipeline without transferring ownership. The separate
explicit settings branch is covered by [provider selection](../providers/README.md).

The VSS client can be fully constructed while the collection of
resource locations is still being read. An exception there prevents
[publication](../client_loading/README.md). A successful null result
allows publication and can leave [OPTIONS discovery](../resource_catalog/README.md)
for the first request. The count includes only definitions with a
positive resource version after successful conversion. A preexisting
client collection wins.

The cache decision assumes an admitted request with a resolved key.
Code 2 represents an earlier admission failure and is unreachable at
that decision. The model takes constructor, reflection, URI parsing
and resource conversion outcomes as observations. It does not create
HTTP clients or contact the selected host.
