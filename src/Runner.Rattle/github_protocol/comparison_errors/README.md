# Exception matching during parser comparison

Both wrappers compare the exceptions before considering returned values. A single exception on one side counts as a mismatch. When both sides throw, a Newtonsoft reader exception or a System.Text.Json JSON exception anywhere in **each** inspected prefix is sufficient to match. Otherwise only equal-length, ordinal message sequences match. The CLR types do not need to agree.

The worker uses a FIFO. It visits aggregate children in enumeration order and uses the single inner exception on the ordinary branch. Null dequeues do not consume a slot. A row in this model represents one non-null visit. The caller supplies the observed breadth-first order, the reader-type test and the presence and text of the message. A null message remains distinct from an empty one.

The [loop proofs](proofs/Invariants.antt) cover arbitrary input lengths. Both readers stop at 50 visits. The last aggregate adds no more children. An ordinary inner exception can still be queued then, but cannot be visited. The queue implementation, runtime type hierarchy, collection traversal and conversion of .NET strings remain host observations.
