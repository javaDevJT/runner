# Local monitor writes and delay

A configured monitor receives one eligible Start attempt and a separate
End attempt. Start needs a nonempty token. Its outcome never suppresses
End once the dispatcher enters the monitored scope. A normal return from
the End send adds two seconds even after a short write. An exception
skips that wait. The monitor does not resend the remainder.

The [specification](specs/Lib.antt) uses optional byte counts for send
outcomes. It checks eligibility against the
[logical payload constructors](../handoff/src/lib.rt) with inert markers.
The [proof](proofs/Lib.antt) treats failure or success at Start independently
of End. EOF is different from either job message because it is attempted
on any assigned socket and a teardown exception can propagate. An
eligible message does not establish transport delivery.
