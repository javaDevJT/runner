# Incoming job payloads

[Source map](sources.tsv) · [Rattle rules](src/lib.rt) · [AnTT contracts](specs/Lib.antt)

This package models the incoming `AgentJobRequestMessage` wire boundary. Its
discriminator inputs come from tokenization. Integer JSON tags stay
integers, and `DiscParsedText` is the integer result of
`Enum.TryParse(..., ignoreCase: true)`, including enum names and numeric text.
JSON parsing, property lookup, numeric overflow, recursive payload values,
template evaluation, and serializer population are outside this pure model.

`StepConverter` chooses only Action (4) and BackgroundStepControl (5).
`ActionStepDefinitionReferenceConverter` chooses Repository (1),
ContainerRegistry (2), and Script (3). Missing, noninteger text, unknown
integer values and other valid enum members select no concrete modeled subtype.
Both converters are read-only. The base `Type` data members carry the numeric
discriminator on ordinary serialization.

The pinned reference converter’s `CanConvert` checks whether the requested type derives from `Step`, although
the converter is attached to `ActionStepDefinitionReference`. The model
records that predicate separately from the tag table. Whether Json.NET invokes
the attached converter for the declared or concrete member type is a runtime
question and is not claimed here.

Pipeline context objects use `t` with string 0, array 1, dictionary 2,
boolean 3, number 4, and case-sensitive dictionary 5. A missing `t` on an
object means string. Scalar JSON strings, booleans, floats, and integers map
to their corresponding context values. Unknown integer tags throw, while a
noninteger `t` returns the supplied existing value. Context arrays and maps
serialize as tagged objects, using `a` or `d` only for nonempty contents.
Dictionary entries are ordered `{k, v}` records.

Template tokens use tags string 0, sequence 1, mapping 2, basic expression
3, insert expression 4, boolean 5, number 6, and null 7. A missing object
`type` means string. Raw scalar tokens stay primitive if file, line, and
column are all absent. Source metadata makes them typed objects. Typed
sequence and mapping objects omit `seq` and `map` when empty. Recursive token
contents remain opaque here. JSON null creates a NullToken. Unsupported raw
JSON kinds return no token. Unknown integer tags are marked unsupported. The
original converter has no constructor arm for them. Integer payloads pass
through Int64 to Double, so large integers can lose precision.

The DTO's deserialization callback expands legacy container aliases and
sidecar entries only when the modern token fields do not already take
precedence. Its serialization callback normalizes empty environment,
defaults, file table, mask hints, variables, and dependency lists to null,
then restores a recorded legacy container alias. `Steps` and `ContextData`
are not cleared by that callback. The `Step` base constructor defaults
`Enabled` to true and its `DefaultValue(true)` annotation suppresses that
value on output. `VariableValue.Value` is always emitted. `IsSecret` is
emitted only when true.

The model records converter decisions and wire shape. JSON bytes, field
ordering, comparer internals, exception messages and recursive token and
context contents remain outside it.
