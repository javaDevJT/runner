# From a parsed command to the first output call

The [extension registry](../commands/README.md) and dispatch rules
derive the worker's numeric routes. These rules use the original
spelling of the command name from either parser. With enhanced
annotations disabled, an exact `notice` returns early, even before a
matching stop token is checked. A case variant reaches the ordinary
case-insensitive lookup.

The `selection` clause checks the production call and its four arguments.
The `registry` clause checks the returned route against the independently
derived extension table. The [registry-agrees theorem](proofs/Lib.antt)
also compares the two definitions for every spelling and gate state.
Swapping arguments can break both return clauses even when the definitions
still agree.

| Route | Manager behavior |
| --- | --- |
| 0 | Return control to the output manager, which may still process a matcher. |
| 1 | End the pause and output the line even with echo off. |
| 2 | Validate the stop token. Only after success output the line. |
| 3 | Add a mask. If the data is nonblank and echo is on, write only `::add-mask::***`. |
| 4 | Run a debug or issue extension without echoing its raw input. |
| 5 | Echo the input when enabled before invoking the ordinary extension. |

The manager's separate stop and resume calls are independent of
extension echo. [Stop validation](../telemetry_exposure/README.md)
uses a live registration test, the reserved name and the token's
UTF-16 length. A token longer than six units is installed as a secret
before the stop line reaches Output. The invalid-token telemetry bit
is set even if the original runner's override admits the token.
The native port refuses that override.

The route function covers the default registry. A token match means
the current nonempty token was registered and matched by the parser.
An unrecognized unpaused name falls back to ordinary input. The
plugin-only extension and a registry modified by insecure token
collisions are outside this decision.

The first-write model accepts the already masked line. It distinguishes
a request to log that line from a literal marker. It does not unmask
content, predict other masker matches or model further extension
output. The [local echo state](../command_feedback/README.md) and
[debug writer](../command_debug/README.md) describe the later calls.
