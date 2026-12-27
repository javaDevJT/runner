# Linux composite environments

Each child starts with the job's **current** global environment. For example, if the previous child wrote `COLOR=green` to `GITHUB_ENV`, a parent that merely inherited `COLOR=red` must leave the new value alone. A parent that explicitly set `COLOR=red` still overrides it.

The [proof](src/lib.rt) uses [ordered dictionary rows](../step_dictionary/README.md). Column one identifies an exact spelling. Column two identifies an ordinal case-insensitive equivalence class and never determines a Linux environment match. Column three identifies the value. Replacing a value preserves the key's position.

Embedded actions append their own keys to a copy of the parent override list, including repeated names across nesting levels. A failed environment evaluation preserves the inherited keys and signals the [condition gate](../composite_execution/README.md). Setup steps still inherit values but bypass this action-specific block. The expression index uses the environment's exact key comparer, even when two names share a case-insensitive class.

The caller supplies ordered dictionary entries and evaluation results. These contracts leave identity assignment, expression evaluation, file processing and mutation of shared objects to their respective implementations.
