# Output write order

Each row carries an exact spelling ID, a case-insensitive ID and a value ID. Equal IDs must represent equal observations under the requested comparer. The proof checks writes over all finite sequences of these observations. It assumes the caller supplied .NET ordinal and ordinal-ignore-case equivalence classes faithfully.

An update keeps the spelling and position of the first matching key and replaces its value. A new key goes at the end. This applies to [step output writes](../step_references/README.md) and the dictionaries exposed to expressions.

For the sequence `A=1`, `a=2`, `A=3`, direct writes leave `A=3`. A background step first buffers two distinct keys, `A=3` and `a=2`. Flushing them in insertion order leaves `A=2` in the case-insensitive dictionary. The [proofs](proofs/Lib.antt) check both cases and updating a pre-existing map. The model assumes insertion-order enumeration for the append-and-replace .NET dictionary used at this pin. It makes no assumption about enumeration after deletions.
