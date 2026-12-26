# Order in objects returned by fromJSON

An object with `{"a":1,"A":2,"a":3}` distinguishes the readers.

| Stage | Entries in enumeration order |
| --- | --- |
| Classic JObject | `a=3`, `A=2` |
| Classic expression data | `a=2` |
| Optional strict expression data | `a=1` |
| Single case-insensitive assignment pass, for comparison | `a=3` |

The first stage is a dependency assumption at the [SDK's pinned
Json.NET version](https://github.com/actions/runner/blob/55f52e57985ab40b2bce0e5747564787525abaae/src/Sdk/Sdk.csproj#L23).
[JToken.ReadFrom](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Linq/JToken.cs#L1912-L1954)
uses default load settings. [Loading an object](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Linq/JContainer.cs#L845-L869)
matches names ordinally and [replaces a property in the existing slot](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Linq/JContainer.cs#L530-L538).
The runner then enumerates [the ordered properties](https://github.com/JamesNK/Newtonsoft.Json/blob/13.0.3/Src/Newtonsoft.Json/Linq/JObject.cs#L247-L249)
and assigns them to a fresh case-insensitive dictionary.

The proof uses [ordered writes](../step_dictionary/README.md) for
both classic stages. Each row has distinct identities for exact spelling,
case-insensitive equivalence and decoded value. The split theorems
cover any division of the property stream, preserving the state of the
current pass. Both stages finish in order for each object. A value ID
can represent a nested object or a null. The proof assumes successful
parsing and key classification. Invalid values are handled by the
[earlier decision](../json_binding/README.md).

The [source guard](sources.tsv) checks runner code. The linked
dependency implementation is reviewed evidence outside that guard.
