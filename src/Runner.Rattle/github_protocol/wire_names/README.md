# Dynamic keys in outgoing JSON

A field declaration such as `variables` does not fix the dictionary keys below it. The VSS resolver passes an enumerated string key through unchanged. Lookups follow the dictionary's own comparer.

| Owner | Equality | Empty collection on a populated object |
| --- | --- | --- |
| Agent properties | Ordinal ignoring case | Included if allocated |
| Link relations | Ordinal | Included if allocated |
| Timeline variables | Ordinal ignoring case | Included after record initialization |
| Issue data | Ordinal ignoring case | Omitted by the copy callback |
| Job outputs | Ordinal ignoring case | Included on normal worker completion with outputs initialized |

The `equivalent` contract takes an observed host comparison whenever the map uses ordinal case-insensitive lookup. The separate `ascii` function proves that comparison for ASCII names directly. Non-ASCII bytes are literal in that helper. A comparer does not establish which spelling a collision retains. The contract for `spelling` begins with the key enumerated by the dictionary.

A [VariableValue](../fields/README.md) has a `value` member even when its value is null. Only a true flag adds `isSecret`. This describes serialized presence. At the job-output boundary a value changed by masking is skipped before the dictionary is sent.
