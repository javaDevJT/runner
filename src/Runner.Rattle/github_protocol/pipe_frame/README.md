# Completing a pipe frame

One message requires two signed words and a body. Each trace describes
a finite prefix of one [stream read](../pipe_trace/README.md). A
pending read, an exception and a completed frame stay distinct. The
first unresolved or failed read determines the observed status. Later
traces are ignored even if a hypothetical later operation would succeed.

Body completion means the decoder returned. The decoder can see a
zero-filled suffix after cancellation at the loop guard. Cancellation
at an awaited operation faults instead. Both outcomes are different
from the integer reader's final cancellation check.

The observed signed body length is supplied by the completed word.
The model assumes successful byte decoding when the reader reaches
that point. Protocol tag validation and JSON decoding follow receipt.
