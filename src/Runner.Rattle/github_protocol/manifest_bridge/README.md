# The second action manifest evaluator

The [method plan](src/lib.rt) separates loading a file from evaluating a
token. For arguments a successful conversion must yield a sequence to
survive the nullable cast. Environment evaluation expects a mapping.
A failed cast supplies a null argument. A thrown conversion prevents the
call and enters the [exception comparison](../comparison_errors/README.md).

The [order proofs](proofs/Lib.antt) include both input and return conversion.
Loading a definition and evaluating composite outputs convert a nonnull
result inside the evaluation try block. A later error while comparing
two successful results is a separate diagnostic path. The plan represents
the converter's observed kind and exceptions. It assumes usable tracing
and leaves JSON encoding to the host.
