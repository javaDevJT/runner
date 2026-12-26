# Configuration attempts and the retry boundary

A successful lookup gives the [first agent](../agent_requests/README.md) or no agent. Lookup failures leave configuration before the write catch block. If an agent exists, the [replacement prompt](../prompt_values/README.md) decides whether to proceed. A declined interactive replacement reads the name and labels again. An unattended duplicate fails. The local error for disabling default labels with no user labels occurs only after a create or replacement has been selected and before entering either write try block.

A successful Runner Admin reply assigns the ID and authorization to the agent already built locally. The two requested flags remain on that object. Legacy VSS returns a replacement object. Check a requested update disablement first, followed by a requested ephemeral lifetime. A false request does not constrain the returned flag. Failure in the write block can repeat an interactive attempt. The same failure leaves an unattended configuration.

Each row of the finite history records the plan and the write progress or result. A plan without a write ignores that field. The trace stops at the first decision that does not re-enter name selection. An exhausted trace ending in a retry still needs another attempt. A completed write proceeds to credential validation and can still fail there.
