# Built-in transfer events

A multi-chunk upload can report the same chunk more than once. The SDK
raises progress after a send returns and before deciding whether to retry
that chunk. The [upload outcome](../upload_attempts/README.md) determines
which processed counters advance. Drained entries count, while the
fatal entry which triggered the drain skips its own increment. An
[exhausted download](../file_download/README.md) counts as processed.

The SDK identifies a trace queue by the [item path](../upload_item/README.md).
The plugin looks up the full local path. The model accepts the observed
dictionary hit and number of dequeued messages. It separates an absent
queue from a present empty one and records the choice of output channel.
Logging failures, actual path contents and trace text are outside the
[proof](proofs/Lib.antt).
