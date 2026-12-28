# Which container manager is available?

At the pin, the provider creates one manager based on the nonempty operator path alone. FeatureManager reads the path again and also requires a true job flag. A path set at initialization and an absent or false flag therefore select the direct branch without a Docker manager. The model records this mismatch. It does not require the native runner to reproduce a null dereference.

`start` composes the [setup decision](../container_setup/README.md) for a Linux job still eligible to start. The third field reports manager availability for the scheduled branch. No branch has an available manager when setup is absent or rejected. The selected manager may still fail its initial checks. A successful registration enables cleanup to read the gate again. `inputs` connects this independent gate to the [action input path](../input_paths/README.md), where an active hook permits an absent container ID.

The job flag is the observed nullable result of `Variables.GetBoolean`. Missing, malformed and false values disable the feature. A nonempty path by itself can include whitespace. It says nothing about a file's existence or safety. Actual registration, environment reads, parsing and execution are outside the proof.

In the Linux worker at the review baseline a raw Boolean or an untrimmed, case-insensitive spelling of `true` permits reading the path. With a true flag, an absent path leaves the direct implementation available and an empty path causes an error. The runtime also checks the path before running any code. Review wrapped whitespace and the empty path separately when aligning this boundary.
