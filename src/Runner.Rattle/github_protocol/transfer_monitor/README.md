# Transfer monitor cadence

The first observation is immediate. Every second iteration can emit a
summary. That can be the first wake after a 5-second wait. Detailed
upload progress suppresses the summary for its own iteration. A finish
signal can end the wait early and the next guard can exit without a
final drain. Neither the scheduler nor a wall-clock guarantee is modeled.

The [percentage examples](proofs/Lib.antt) assume the ordinary unchecked
Int32 multiplication in the pinned plugin. For a count and total of
21,474,837 the intermediate becomes negative and the reported percentage
is −99. Counts outside nonnegative Int32 and totals outside positive Int32
are outside this model. Its return type distinguishes those cases from a
computed zero. These numbers describe output and do not select retries.
