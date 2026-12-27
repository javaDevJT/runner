# Step names and timeline updates

A server can supply both `DisplayName` and `DisplayNameToken`. The
[ActionRunner branches](sources.tsv) prefer a nonempty legacy string.
A token, when present, takes precedence over a generated name even if
it cannot be used. Repository references join name, path and ref.
Container references use the image. A script uses the first scalar
input whose key is `script` ignoring case. The token evaluator and
its availability checks supply the observed evaluation result.

[The formatter](src/lib.rt) calls the shipping selector, leading trim
and line scanner. Only a space, tab, carriage return or line feed can
be trimmed. The first line retains trailing whitespace. Only generated
labels get `Run `. An empty input returns the empty string, while an
all-space nonempty generated label produces the prefix alone.
The proof works on UTF-8 bytes. All delimiters are ASCII.

An initial evaluation can leave the token's provisional display string.
When the main stage starts, the step runner can evaluate it again before
checking the step condition. Only a new full evaluation triggers masking
and a timeline update. The name getter then substitutes `run` for an
empty backing string. The [masking model](../redaction/README.md)
describes the separate secret replacement step. The patch contract
uses its observed output and describes queuing, leaving delivery to the
[publication policy](../publication/README.md).
