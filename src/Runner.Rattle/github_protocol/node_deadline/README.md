# Waiting for a packaged Node helper

The C# worker handles regex hints and console transport without these
helper startup deadlines. The source ranges identify the responsibilities
that require the local [process vector](../process_arguments/README.md).
The time limits below describe the Linux implementation.

In `src/node_channel.rt`, `Channel::connect` first tries the socket. A
successful attempt wins even at the deadline. After a miss, a child
status error or exit stops the loop. With a live child, a retry sleeps
10 ms and tries the socket again. The policy checks elapsed whole
milliseconds after the miss. It allows another attempt below 15,000 for
masks and below 3,000 for console traffic. For every elapsed value from
3,000 through 14,999, only the masking helper can still retry.

For Results, `Channel::ready` checks a byte on an inherited socket pair.
The first read follows setup reporting. An available ready byte wins
even if reporting took the entire startup budget. After a miss the same
console policy uses the elapsed time since launch and the worker polls
for up to 10 ms. A wrong byte or EOF ends startup immediately.

The pathname sockets have separate read and write timeouts of two
seconds for masking and 30 seconds for legacy traffic. The Results
socket has a 50 ms write timeout after readiness. The parent's socket
pair to its legacy feed subprocess has a separate lifecycle.
The proofs assume the observed status, connection result and monotonic
clock reading. They do not bound OS scheduling or prove socket progress.
