# Update observations grouped by report

The input is one release update starting with an empty queue. Use the
states returned by `update_stages::requests`, in order. The download
progress message runs before the URL is enqueued. On success the next
message reports the URL, transfer details, optional verification timing,
extraction and copy. A later wait failure reaches the final report with
just its exception. A failed transfer can leave earlier observations in
the queue for the final report. A final report can have an empty trace.

The `last` argument describes the last producer reached on a failed
download. The `Waiting` notice implies a successful copy. The caller
supplies the observed check result and whether a digest was required.
The model assumes the queue operations, clock and local progress writes
succeed, with no competing producers. Separate rules cover interleaved
arrivals, failed requests, query encoding and debug-only mock packages.
