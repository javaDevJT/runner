# Service client initialization

Five runner wrappers check a stored flag before SDK calls. For these
wrappers the flag starts false and is raised immediately after assigning
the client. A failed reconnect does not clear it. The model identifies
the connection attempt that last wrote each field and represents the
flag by the presence of its client. The initial state has no fields set.

| Wrapper | First assignment | When the client changes |
| --- | --- | --- |
| Broker, Run Service | Store the URI before calling the raw factory | After both factory and client acquisition return |
| Actions Run | Store the established VSS connection on return | When the connection returns the requested client |
| Job, Location | Store the supplied VSS connection before authentication | After successful preparation and client acquisition |

The [proof](proofs/Lib.antt) distinguishes the identity of the retained
client from the separately stored Run Service request URI. If a caller
catches a reconnect failure and goes on to call that same wrapper,
these can refer to different attempts. This is a conditional property
of the C# assignments. It does not predict a retry or instruct the
Linux worker to send credentials across destinations.

The model uses [broker replacement](../broker_rotation/README.md) for
the two successful assignments. Its inputs are the outcomes of ordered,
non-overlapping initialization steps, with each completed attempt
observed before the next call. Client identity is an opaque label.
The model excludes concurrent access, transport internals, the broker
socket probe, launch and Results initialization, and the separate
[three-channel runner service](../runner_channels/README.md).
