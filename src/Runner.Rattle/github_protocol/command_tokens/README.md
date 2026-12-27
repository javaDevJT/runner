# Listener argument token decisions

The first double-dash prefix permanently enters option mode. A bare `--` has this effect even though it supplies no name. The parser treats `--key=value` as the start of a key containing an equals sign. A leading dash on the next token prevents it from supplying a value. The exact token `/?` is recognized at any point.

The argument dictionary and secret key set use ordinal case-insensitive comparison. The [startup model](../startup/README.md) supplies the recognized secret names. Only an accepted argument adds its raw value to the secret masker. An empty token can still be a value here. Its use during validation is a separate decision.

These contracts assume the runtime's prefix comparison recognizes the literal ASCII hyphens. Whitespace trimming and culture-specific command comparisons are caller observations.
