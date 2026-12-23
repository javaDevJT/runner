# Property lists and repeated keys

The caller supplies the original property suffix and its .NET trim result. The [shipping selector](../command_properties/README.md) chooses between them. Only the whole modern suffix is trimmed. A space after a comma still belongs to the next key. The supplied `has_suffix` observation means the first space occurred after at least one command character.

The scanner splits on the selected delimiter and emits the accepted pairs in order. Empty fields, missing separators and missing values produce no write. Escape sequences are still encoded at this point. The [decoder](../commands/README.md) runs on values before the dictionary update.

A dictionary row uses three observed identities for the case-insensitive key, its spelling and its decoded value. Repeated assignments keep the first spelling and position and use the last value. The reference comparison uses .NET ordinal ignore-case. The Linux worker's byte comparison covers ASCII keys. Supplying equivalent comparison classes, decoded values and the correct trim result is a caller obligation.
