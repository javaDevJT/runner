# From process completion to the caller

Each decision takes the observed output signal winner and the [reader state](../process_readers/README.md). An output winner causes another pump. A completion winner requires a final pass through both queues. The snapshot records whether stdout and stderr yielded lines, including empty lines. Either pump uses [stderr first](../stream_delivery/README.md) before dispatching stdout. This does not impose a total order across snapshots or promise that later bytes arrive.

Once the final pass has returned, cancellation takes priority over process status. If cancellation was already visible, the invoker awaits the registered callback. It checks the token again before reading the exit code. A later cancellation can therefore abort even when no join was required. The token is monotone. A false later observation never undoes the earlier one.

A strict call surfaces a nonzero code as a process exception. Other calls return the signed code to their caller. Observations assume the output handler and status access themselves succeed. There is no assumption that a canceled or stalled process eventually exits.
