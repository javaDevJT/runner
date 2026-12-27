# Stop tokens in job telemetry

At the pin the worker appends an ActionCommand message for an invalid token **before** deciding whether to reject it. This message includes the supplied token. Invalid means empty, a collision with the live command set, or the reserved name `pause-logging` ignoring case. The initial [command set](../commands/README.md) can change. An accepted token joins that set and a successful resume removes it even if it had been a command already.

Only accepted tokens over six UTF-16 code units are registered as secrets by this command. The two Boolean inputs are the parsed process and step overrides. A rejected collision can therefore create a record without registering its token. So can an accepted short collision. The original tests a .NET string. For representable input the specification counts UTF-8 lead bytes, counting a four-byte sequence twice. The induction in [the proofs](proofs/Lib.antt) shows that a running counter capped at seven preserves the full count up to this threshold. The reserved spelling uses ASCII case folding.

| Token | Job message | Mask installed by this command | Processing |
| --- | --- | --- | --- |
| Valid | No | Above six units | Pause |
| Invalid and neither override | Yes | No | Reject |
| Invalid and either override | Yes | Above six units | Pause |

The later [job masking pass](../job_telemetry/README.md) can still find a secret from other sources. The delivery proof takes the already masked copy. It cannot show that an arbitrary raw token is safe for publication. The production output parser may deliberately reject overrides or register additional masks using byte length. These decisions describe the pinned command manager independently.
