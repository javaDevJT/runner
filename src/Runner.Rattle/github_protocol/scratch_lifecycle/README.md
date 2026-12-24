# Lifetime of the job's temporary directory

The original worker sets `runner.temp` to the work root's `_temp` directory before starting its contents-only deletion. This first call uses job cancellation. A logged deletion exception still leads through the `finally` block that ensures the directory exists. Failure of that operation escapes. The end-of-job cleanup uses no job cancellation and never recreates the directory.

Both calls request best-effort deletion of contents. A missing directory causes no enumeration. The flags describe the request to the deletion helper. They cannot guarantee removal of every entry. The `deleted` input means that the helper returned normally, including its own recovery for individual entries. It does not mean the directory is empty.

On a completion path the worker drains its queue before the second cleanup. On both success and failure the queue helper clears its reference in a `finally` block. The outer cleanup therefore cannot drain it a second time. Only a failure propagated from the legacy completion path requests an update to the final result. The three drain flags distinguish an attempt during completion, an attempt on outer exit and a request to merge failure.

The native worker isolates each job in a private scratch directory. The cleanup timing and storage location here describe the pinned C# implementation. Deletion, creation, cancellation and directory metadata are inputs. No filesystem or scheduling guarantees follow from these flags.
