# Event payload writes

[ActionRunner](sources.tsv) calls the writer after registering any
post action and before setting the repository and ref. Each invocation
that reaches this point can replace the file. The administrator's start
and completion hooks first require an existing script. This model begins
after validating the hook data or reaching the action call.

The reference creates `_github_workflow` under the temporary directory
before the [context lookup](../enterprise_gate/README.md). If the event
is missing, the caller continues and any old path survives. An unreadable
field, including a null receiver, fails the call. A string is written as
its value, including an empty value. Other fields use indented token
JSON. The file is `event.json`, encoded in UTF-8 without a byte-order
mark. The worker sets `github.event_path` after a successful write.

The [proofs](proofs/Lib.antt) check the order and consequences of these
decisions for each observation. The host supplies decoded values, JSON
serialization, path combination and filesystem outcomes. A failed write
can leave the file changed even though the old context field persists.
No theorem here asserts atomic replacement or identical JSON bytes
across serializers.
