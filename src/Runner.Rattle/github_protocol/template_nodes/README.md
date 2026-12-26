# Template definitions reached by the Linux worker

The [source guard](../templates.py) starts at the worker methods and follows every property type, loose key and value, sequence item and ordered alternative. It reaches 25 action definitions, 22 legacy workflow definitions and 25 newer workflow definitions. Seven built-in types shared by the SDKs account for unrestricted tokens, including a mapping of strings to arbitrary values and a sequence of arbitrary values. Closure is computed on types, so recursive inputs need no finite nesting assumption here.

`shape` returns the form, the nonempty requirement and the expression flag. For example, only the newer workflow definition marks the snapshot condition as an expression. The actual reader and evaluator determine when expressions are expanded. `loose` returns both extra key and value types. The action root permits unknown nonempty names with unrestricted values, while a composite step selects either a run or uses mapping.

Each [equation](specs/Lib.antt) is checked against the selected JSON definitions and the two implementations of the built-in types. An unknown definition constraint or a dangling reference stops the source check. The guard does not treat a full workflow document as a worker input.
