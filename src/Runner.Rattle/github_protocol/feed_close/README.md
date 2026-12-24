# Closing the console connection

Both live feed servers request a normal close at disposal. Only
Actions can also close after [excessive send failures](../feed_delivery/README.md).
That path requests InternalServerError before clearing the client.
Each call requires a present client and sends the literal description
`Closing websocket`.

The last two values in `issue` indicate whether to forward the batch
cancellation token and whether to await the close task. Disposal
supplies no cancellation and returns a completed value task. The
catch handles an exception thrown synchronously by the call. A later
fault on the returned task has no observer at this site. These
contracts describe call selection and ownership, leaving actual
frame transmission and socket teardown to the host.
