# Legacy log recovery in the Linux listener

The first two decisions compare endpoint positions. The C# recovery
lookup recognizes an exact `SystemVssConnection`. The usual worker
lookup ignores case. Under the Linux adapter's additional requirement,
both must identify the same row. A second differently cased endpoint can
therefore suppress a recovery that C# would otherwise attempt.

`allowed` calls the production recovery gate. `compare` pairs it with
the reference dispatch decision. For the same candidate pages, endpoint,
credential validity and observed connection result, both perform the
same timeline GET. The reference can also initialize a Run Service
connection that it never uses for this purpose. Linux omits that call.
`reads` then adds the stricter endpoint requirement and proves it cannot
introduce an extra timeline read.

The native input covers complete masked records from one job's spool.
The reference first checks its shared paging directory. This proof
assumes equal availability when comparing behavior. It does not equate
the two storage layouts, prove that masking ran or assume connection
success. A pending join, a worker exception and an earlier cancellation
write failure alone cannot authorize a read.
