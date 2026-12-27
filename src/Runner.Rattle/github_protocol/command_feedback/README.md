# Local echo and global debug

A job starts with two switches derived from `ACTIONS_STEP_DEBUG`.
An execution context copies its parent's echo setting as it is
created. The debug gate is global. Changing echo affects the next
command in this context, including whether a subsequent echo command
prints its own input.

The model consumes a parsed job Boolean and the result of trimming
the echo argument. ON and OFF accept ASCII case variants. A missing,
empty or otherwise invalid argument signals failure without changing
the setting. Successful changes send a confirmation to the
[debug writer](../command_debug/README.md), including when echo was
just switched off.

On extension failure, the manager emits a first error and then reports
the exception separately. An extension opting out of echo gets its
canonical name in that first error. Every message still goes through
the normal masking path. This rule makes no claim about exception
text, number of log destinations or the final job result.
