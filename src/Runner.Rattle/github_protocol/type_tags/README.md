# Step and reference tags

Two [read-only converters](sources.tsv) consume `Type`. A step can be Action (4) or BackgroundStepControl (5). A reference can be Repository (1), ContainerRegistry (2) or Script (3). [Declarations](../enum_values/README.md) supply the number and CLR name. Both numeric JSON and successful string parsing select the same table by value.

There are two distinct unsuccessful paths in each converter. Missing properties, invalid token types, unsuccessful string parsing and non-object input return null before the switch. An integer with no corresponding case leaves the target null at `serializer.Populate`. The proof records that call site and leaves the library's resulting exception or behavior open. Conversion overflow precedes the model. The reference converter's [CanConvert question](../payload/README.md) is separate.

The Linux [workflow reader](../../src/workflow_job.rt) trims string tokens and normalizes a successfully parsed signed 32-bit decimal to its standard spelling. Numeric JSON tokens take their original spelling. The proof binds the actual case and decimal selector after these observations, including the fact that a number token cannot match an enum name. General CLR composite-name parsing, Unicode case equivalence, object population and required subtype fields remain outside this selector.
