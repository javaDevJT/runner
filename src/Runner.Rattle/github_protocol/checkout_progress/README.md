# Git operation failure order

The source providers check the last exit from each retried command.
A nonzero fetch result takes precedence over the next cancellation check.
For a returned LFS error, positive depth adds a warning and the provider
requests the last LFS log at every depth. Ordinary checkout has the same
warning rule and omits that log request.

The next explicit cancellation check runs only for requested submodules.
A sync failure prevents update. The completion contract connects this
sequence to the state producer for every combination of prior success,
submodule selection, cancellation and command outcomes. An earlier
exception or an unsuccessful credential write cannot reach the finish
operation. The saved-state model records the write separately.

Inputs represent normal returns from external processes. A thrown
cancellation during a command, a failed log read and a failed output
write can interrupt the provider before these decisions.
