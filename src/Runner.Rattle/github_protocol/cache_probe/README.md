# Looking up a service after a local cache operation

The SDK's expiration test requires both availability and local
freshness. A cache can fail a disk read without taking the expired
branch. Whether a particular in-memory entry is still present depends
on the stage at which the read failed.

The [combined proof](proofs/Lib.antt) covers the exact expiration
instant, a previously recorded miss, and the revision returned after
a failed read. It takes the post-read dictionary observations as
inputs. The watcher changes freshness only if a callback was delivered.
These flags make no assertion about filesystem events or lock timing.
