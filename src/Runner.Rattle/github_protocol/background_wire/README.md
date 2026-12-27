# Background metadata on the wire

A child record receives four fields if it has a background flag, control type or parallel group. Target IDs alone do not activate this copy. Queue coalescing retains a true background flag and takes the most recent **non-null** control type, target array and group. A later empty array clears the earlier targets.

| Value on the record | Legacy timeline | Results step update | Run Service step at completion |
| --- | --- | --- | --- |
| True background flag | `isBackground` | `is_background` | `is_background` |
| Present control type | `backgroundControlType` | `background_control_type` if nonempty | `background_control_type` |
| Present target array, including empty | `backgroundControlStepIds` | `background_control_step_ids` | `background_control_step_ids` |
| Present group | `parallelGroupId` | `parallel_group_id` if nonempty | Omitted |

The [record projection](src/lib.rt) links the [target selection](../background_plan/README.md) to the [legacy](../timeline_fields/README.md) and [Results and Run Service](../fields/README.md) serializers. A wait for unknown names can therefore produce an empty JSON array on all three paths. The proof checks individual fields given the record observed at each send site. Whether the task ran, which records were in a batch and successful network delivery are separate questions.

See the [source ranges](sources.tsv) and [counterexamples to exchanging send paths](proofs/Lib.antt).
