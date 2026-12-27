# Joining a prior assignment

Both self-updaters wait for the selected dispatch before proceeding. Registering a [cancellation callback](../dispatch_cancel/README.md) does not cancel the await. If the selected worker faults, the wait wrapper catches the exception and still attempts to remove the map entry. Neither wrapper scans past a stale queue head.

The [prior-job decision](../leases/README.md) consults the **incoming** job type. A new Run Service job, a missing legacy request and shutdown can take direct cancel-and-join paths. Those paths return before the helper's final removal block. A live legacy request with a final server result has a separate 45-second race. If the worker wins, its subsequent await catches a task failure and attempts removal. A failed request lookup instead awaits cancellation inside the catch. A worker fault there replaces the original error.

Shutdown wraps that helper in another try and finally. A dispatch already complete on entry reaches two removal attempts. A running dispatch that finishes through the direct path reaches one. The counts describe calls to `TryRemove`. Only a successful call disposes the object that was removed. The model assumes disposal, registration and bookkeeping succeed and treats completion races as observations. A finite pending trace cannot establish eventual shutdown.
