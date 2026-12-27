# Workspace tracking and publication

The [preparation proof](src/lib.rt) distinguishes three read outcomes. A missing file or a decoded null result triggers creation. A read or decoding exception stops the operation. A loaded record keeps its paths and updates only the top-level last-run timestamp during preparation. The fresh constructor also timestamps the initial repository.

After a successful save the [cleanup plan](../workspace_cleanup/README.md) can still fail. For example, on a new repository with `clean: outputs` and no pipeline directory the tracking write can succeed before enumeration fails. The save and the [context publications](../workspace_paths/README.md) therefore have separate outcomes.

A present file with a decoded object is represented by `Some(true)`, a null result by `Some(false)` and an exception by `None`. The directory result covers every planned operation. Serialization, path validity, races, the clock and successful filesystem effects require independent observations. Failure of a write does not imply the previous bytes survived.
