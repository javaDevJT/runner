# How a service definition changes on disk

The writer emits only positive resource versions. On a subsequent
read a missing node becomes zero. For the three API versions the
property getters use two components. A version such as `7.2.4` is
written as `7.2`. The model projects the components of a valid
System.Version before the external formatting step.

An absent display name is legal for the writer. It fails the
[reader’s identity check](../cache_definition/README.md). A fully
qualified service with no location mappings still emits its group
when the list is empty. Attempting to enumerate a null list fails
during document assembly. Other modes omit the group.

The [examples](proofs/Lib.antt) assume ordinary XML and GUID conversions
and examine these selectors separately. A whole document must also
satisfy the header and every other row.
