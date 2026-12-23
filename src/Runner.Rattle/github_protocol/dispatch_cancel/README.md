# Cancellation and message ownership

A cancellation identifies a job by GUID. The dispatcher consults its [map of job handles](../dispatch_registry/README.md) independently of queue order. A missing entry returns false. A found dispatcher returns true even if one of its token sources disappeared before the inner call took its lock. In this case no new cancellation signal or timeout is issued.

The listener retains the message only on a miss while updating or after accepting a one-shot job. If signaling or scheduling throws, the deletion flag has not been changed. The listener's finally block still requests deletion, subject to [transport and session rules](../sessions/README.md). This proof tracks the choice to call the listener, without claiming successful acknowledgement.

The listener first requests cooperative cancellation through the dispatcher. It then schedules a separate kill token after the [grace interval](../leases/README.md), with a 60-second minimum request and 15 seconds reserved. A callback during the updater wait requests 60 seconds. Terminating a runner can take a different route that signals the cooperative token directly.

The proof starts with a decoded message and normalized TimeSpan ticks. It distinguishes failures while requesting cancellation and scheduling a timer. Lock acquisition, callbacks, exceptions from the runtime, timer replacement, task completion and the actual delivery of a message are observations.
