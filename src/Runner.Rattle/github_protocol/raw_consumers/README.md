# From a raw response to the next runner action

The [raw entity rule](../raw_entity/README.md) applies after any
transport-level authentication challenge. The broker uses the same
typed HTTP reader as acquisition. No credential selection or acquisition
request is implied by reusing that reader.

| Returned observation | Caller effect |
| --- | --- |
| Null session | The SDK returned normally, but there is no session to dereference |
| Session object with an empty GUID | The object exists and the separate ID check still matters |
| Null message | Keep the broker's error count and poll again |
| Real message | Return from this poll loop and start the next call with a fresh count |
| Null acquisition or renewal | A successful HTTP status has supplied no usable job or lease |
| Completion without a body | A successful status suffices |

The session result tracks what the upstream SDK returned. The native
listener can reject a missing or unusable session earlier. The Run
Service result pairs that same SDK observation with the production
admission decision. It leaves the cause of a failure, the surrounding
retry budget and how a JSON parser classifies a fault to their own
checks. No default value can authorize starting a worker.
