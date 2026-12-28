# Core condition trace events

On a successful StepIf path the template evaluator omits its headers
and the token gives the parser a no-op writer. Evaluation still sends
an Evaluating event, sometimes an Expanded event, and a Result event.
The [proofs](proofs/Lib.antt) cover both reasons for omitting Expanded,
including the special case of a quoted numeric result. These events
are a subsequence. Functions may add events of their own.

The evaluation writer invokes its own masker before forwarding a line.
The token path supplies a null masker to Evaluate, so the expression
node constructs one. This fact does not establish that the masker knows
all job secrets. The model records events and comparisons only and
never constructs the trace text.
