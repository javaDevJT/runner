# Direct Docker command layout

Job and service setup use `create` followed by `start`. An action uses `run`. The [ordered proof](proofs/Lib.antt) keeps their builders separate.

* Creation puts network and alias before the [port declarations](../docker_bindings/README.md) and raw create options. The entry point follows the [mounts](../docker_volume/README.md).
* Action execution always includes the working-directory and removal flags. It places its entry point between the [environment](../docker_flags/README.md) and the network. Neither an alias nor raw create options have a position here.
* Both put the image before entry-point arguments, including an empty argument string. The final join preserves the separator on either side of an empty fragment.

The model records groups in order, including groups such as ports that may expand to zero entries. Entry-point quoting and the final space join are byte-level operations on the observed fields. This proof concerns the reference builder before process parsing. Container hooks consume structured fields separately.
