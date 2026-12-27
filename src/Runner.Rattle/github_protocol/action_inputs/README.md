# Action input resolution

Start with the evaluated `with` mapping in enumeration order. A missing or null mapping supplies no entries. Each row uses the exact spelling, case-insensitive class and value IDs from the [ordered dictionary](../step_dictionary/README.md). The converter assigns by case-insensitive key. The proof for repeated keys concerns that setter, independently of earlier template checks for duplicates.

Visit manifest inputs in declaration order. Keep any supplied value, including an empty one, with its original spelling and position. Evaluate a default only for a missing key. Without a default, the manifest reader inserts an empty string even for a required input. A failed evaluation of a needed default prevents handler invocation.

The [proofs](proofs/Lib.antt) use a failed default as a witness that supplying the key avoids evaluation. They also show that an unknown key remains visible and that reversing the manifest order cannot reorder supplied inputs. The model takes expression results and comparer identities as observations. It assumes insertion-order enumeration for these append-and-replace dictionaries.
