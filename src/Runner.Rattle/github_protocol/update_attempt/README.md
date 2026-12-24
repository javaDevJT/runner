# Package download attempts

Both clients create a fresh HTTP client on each of three attempts.
`headers` reports whether a request exists, the bearer token argument
if selected, and the retry marker. Its outer `None` denotes an index
outside the loop. The inner `None` means no package authorization.

The stream request receives the URL alone. The linked timeout and caller
token are supplied to the copy and flush. Only a cancellation exception
with a signaled caller token escapes the inner catch. A different exception
can still reach the retry branch after caller cancellation. The linked
token then determines whether to log the timeout warning.

`failure` refines the propagation input to `updates::download_failure`.
`next` collapses terminal failure modes after this distinction. Timeout
parsing, token observations, client policy, creation of the timeout source
and network effects remain external. The retry catch begins after setup.
