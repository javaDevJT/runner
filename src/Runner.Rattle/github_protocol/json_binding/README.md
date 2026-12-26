# Assigning an expression property

The binding operates on one observed dictionary lookup. The caller
decides whether the key is present under the current comparer. A
present property with a null value is still present.

| Incoming property | Classic context | Optional strict reader |
| --- | --- | --- |
| Value fails to decode | Fail | Fail |
| Name absent | Append | Append |
| Name present | Replace the value in place | Keep the earlier value |

The first spelling and position survive in both readers. Slot output
is the target index. Only an insertion uses the current count. An
index observation is supplied by the dictionary, so this decision
does not independently validate a possibly corrupt index.

The classic context receives the properties already ordered by
JObject. Exact duplicate removal in Newtonsoft precedes this write.
Strict reading takes token pairs directly and still evaluates the
value of a duplicate before deciding to keep the earlier entry.
