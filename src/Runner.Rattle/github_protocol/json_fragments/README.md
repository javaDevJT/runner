# Memory reservations in toJSON

The worker passes its template memory limit of 10 MiB to the expression
engine. The expression writer constructs a new local counter with that
limit. Every emitted fragment has positive width. On this domain the
production `format_charge` decision agrees with the JSON writer's
reservation rule. An empty input string still writes two quotes.

An object with key `a` and value `1` emits four fragments.

| Fragment | UTF-16 units | Cumulative bytes |
| --- | ---: | ---: |
| Opening brace | 1 | 28 |
| LF, two spaces and the quoted key | 6 | 66 |
| Colon, space and digit | 3 | 98 |
| LF and closing brace | 2 | 128 |

The proof relates any successful reservation to its exact fee and bound.
The list proof permits splitting the stream anywhere. Once the prefix
fails, no suffix can make it succeed. The source adds before writing.
An empty array or object has one two-character fragment and costs 30
bytes.

These results concern the writer's local counter. They make no claim
about additional evaluation memory, template charges, process memory,
or independent limits imposed by other callers of the SDK.
