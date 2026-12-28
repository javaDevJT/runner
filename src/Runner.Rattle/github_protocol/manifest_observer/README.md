# Which action comparison can report a difference

The [five methods](../manifest_bridge/README.md) choose between the
[loaded definition](../manifest_equality/README.md), composite outputs,
container arguments, container environment and default input text.
Only the selected [comparison](../manifest_result/README.md) contributes a
candidate report. The primary result always survives.

If both evaluations succeed but the comparison evaluator returns null,
the wrapper skips its comparer. A mismatch and a comparer fault share
one action flag. A previous workflow diagnostic leaves that flag alone.
The [proofs](proofs/Lib.antt) preserve both flags. A thrown evaluation or
conversion follows the separate [exception path](../comparison_policy/README.md).
