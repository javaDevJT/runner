# Token callbacks across HTTP attempts

The [transport result](../poll_failures/README.md) distinguishes delivery, refresh and denial. Delivery alone does not tell the caller which callback ran. An ordinary 500 can validate the current token. A terminal raw 407 reaches the caller after invalidation. A final 401 on that channel instead raises an unauthorized exception. The two callback flags describe an existing provider on the original send, before any replacement.

A successful raw refresh calls `GetTokenAsync` once with the failed token and once more with null as the next loop iteration begins. A cached result can satisfy the second call. The VSS handler carries its refresh result directly into the next iteration and appends an empty `X-VSS-UserData` value to the request. An exception from the refresh itself prevents that append.

The counts describe method calls assuming a continuing token provider and successful callbacks. They imply no fixed number of HTTP requests to an identity service. The [validation rules](../token_validation/README.md) apply inside the validation callback.
