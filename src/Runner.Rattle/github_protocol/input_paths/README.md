# Job container paths used in step inputs

A configured job container requires an ID unless hooks are active, even when template path rewriting is disabled. The caller reads `DistributedTask.UseContainerPathForTemplate` with the [strict variable parser](../child_environment/README.md). When enabled, the job setup also publishes `github.host-workspace`.

The [selection and traversal contracts](src/lib.rt) distinguish three valid input sources.

* With the flag disabled, use the original expressions.
* With the flag enabled on a host, use a clone.
* With the flag enabled in a job container, visit the cloned `github` dictionary, then `runner`. An error in the first prevents the second.

At each depth the exact property name `host-workspace` protects its entire value. Nonempty strings enter step-host resolution, ordinary dictionaries recurse and arrays remain untouched. The case-sensitive dictionary branch invokes an assertion for the other dictionary type at this source revision. The two classes independently derive from `PipelineContextData`, so the assertion fails.

The step host trims all double quotes from both ends. An ordinary prefix match against any nonempty volume source allows a [job container mapping](../subject_mounts/README.md) to run. The mapping then checks an exact path or slash descendant in list order. A prefix such as `/work` can pass the first test for `/worker` without matching the second. The prefix proof covers byte comparisons for ordinary ASCII paths. It does not establish culture-sensitive equivalence for other strings.

The caller supplies the dictionary tree, each type and traversal result, and the UTF-8 view of the trimmed bytes. This path precedes action input evaluation. [Container action environment translation](../action_mounts/README.md) has separate rules.
