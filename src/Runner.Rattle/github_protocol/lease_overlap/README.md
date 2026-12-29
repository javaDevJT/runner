# Renewing while a completion waits

The [completion owner](../jobs/README.md) determines which timers can still run. In the ordinary dispatcher path the worker awaits a Run Service completion or a legacy plan event before returning its exit code. While that work is in flight, the listener can still be renewing. The old queue finish request instead follows the [renewal join](../lease_join/README.md).

Consider an uninterrupted renewal delay beginning at time zero. A generic completion failure at 57 seconds starts a [five-second wait](../completion_control/README.md), even on attempt five. The nominal renewal deadline at 60 seconds falls inside the wait.

| Completion path | Can renewal be due during that wait? |
| --- | --- |
| Run Service | Yes |
| Legacy plan version eight or higher | Yes |
| Earlier legacy plan | No. The listener has already stopped renewal. |

A terminal exception has no such delay. The [theorems](proofs/Lib.antt) exclude both endpoint ties from the strict interior test. The comparison concerns nominal deadlines, with the starting offset and continued lease ownership supplied as observations. It makes no prediction about the scheduler, message delivery, service acceptance or which task wins a tie.

The Linux listener snapshot waits for the worker and then calls the reporting code outside that wait loop. Its timer checks therefore end before these report retries. Verifying the interval, owner and retry count separately leaves this ordering difference visible.
