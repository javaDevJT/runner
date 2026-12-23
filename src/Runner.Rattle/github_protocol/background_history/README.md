# Background history for a single step name

The [coordinator](../background_run/README.md) and the [timeline plan](../background_plan/README.md) use separate sets. The proof follows one original spelling and its reporting class across a finite history. It records whether a step was declared, whether a task was ever registered, whether the timeline target is covered, and whether the exact runtime name was marked completed or explicitly canceled. Registration survives a later skipped declaration. A registered task need not be running.

| History seen by the worker | Observable consequence |
| --- | --- |
| Named wait or cancel finishes before the same name is registered | It can mark the name completed before registration. The later task can miss the implicit and final waits. |
| Target differs from the declared spelling only by ASCII case | The timeline can resolve it while the control misses the task. If there is no other implicit wait, the safety net can select it. |
| A control is planned but skipped | Coverage remains. No task is marked completed by that control. |
| Another name requires an implicit wait-all | That control can wait for this task even when its external ID is absent from the implicit target field. |
| A cancel helper throws | The explicit cancellation marker survives. A missed flush can be retried by the safety net if processing reaches it. |

These are conditional traces of the [pinned source](sources.tsv). The model does not assume GitHub accepts forward references or case variants. The two comparisons can be supplied independently for a host-provided equivalence class. [Single-target matching](../background_policy/README.md) calculates them directly for ASCII names.

The [late completion example](proofs/Lib.antt) follows an unfinished task whose grace wait timed out. A missing result is stamped canceled and the control flushes pending state. With no intervening named wait the completed marker prevents another automatic flush. A later deferred output can stay unpublished while a later failure still reaches the final result. The model takes the value seen at each observation as input. It makes no timing guarantee about real processes.
