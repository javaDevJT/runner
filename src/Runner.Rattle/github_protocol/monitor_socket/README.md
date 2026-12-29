# Optional TCP job monitor

This is a separate service from the VM socket notifier. The listener
calls the monitor before constructing its job dispatcher. The
[connection model](src/lib.rt) takes the output of a colon split, IP
parse and Int32 parse. A failed number parse leaves the integer at zero.
Only an attempted Connect has an observable port in this model.

The model distinguishes a new socket from a connected one. A failed
Connect is caught after the field has been set. If Dispose runs, it
attempts an EOF write on that socket even though Start and End were
ineligible. The [teardown examples](proofs/Lib.antt) track the EOF and
shutdown attempts and the two remaining state bits, including the
state at an exception. Address parsing and the network stack are outside the model.
