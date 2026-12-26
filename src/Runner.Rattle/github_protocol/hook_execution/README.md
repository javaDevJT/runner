# Container hook execution

The [command names](../sdk_scalars/README.md) belong to the local interface.
The hook can change the job context, the next action's environment and the
result sent to GitHub. State handles represent decoded JSON objects. An
object's contents and the shell's execution are outside this contract.

| Command | State sent | Reply consumed |
| --- | --- | --- |
| `prepare_job` | None | Save state, then publish [job and service context](../hook_context/README.md). Require `isAlpine` when a job container exists. |
| `run_script_step` | Saved object | Update only for a non-null object. Keep empty pieces of the split argument string. |
| `run_container_step` | Saved object | Same state rule. Drop empty argument pieces. A Dockerfile clears the image. |
| `cleanup_job` | Saved object | Still read, delete and validate a reply. Ignore replacement state. |

The manager creates the response file before calling the script. A failed
step skips the read. Loading a present file precedes deletion and deletion
precedes validation. A missing file and a decoded null are distinct for a
required reply. An optional null is harmless on a step. Service-only
preparation still accesses `response.State` without a null check. Its caller
therefore fails even though the lower-level read permits an absent reply.

`Unreadable` includes a read or typed decoding exception, including a state
that cannot be read as a JSON object. `Null` means a successful load returning
no object. `deleted` records whether the deletion call returned normally.
