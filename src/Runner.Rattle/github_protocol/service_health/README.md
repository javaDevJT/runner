# Readiness and failure reporting

The direct Docker provider checks services in order after [every start](../container_engine/README.md) succeeds. It skips the job container. An inspect returning no line or an empty first line initially means there is no health check. After a `starting` response only `healthy` succeeds. Both labels ignore ASCII case and retain whitespace. A canceled delay or thrown inspect interrupts the sequence.

The SDK draws an integer from 1600 through 2399 milliseconds. Starting at attempt zero, the interval is 2000 plus the draw times one less than two raised to the attempt, capped at 32000 milliseconds. At attempt four a draw of 1600 still gives 26000 milliseconds. Every allowed draw reaches the cap from attempt five. The proof uses the capped multiplier 31 for that entire tail. Inputs are nonnegative retry indices before signed counter overflow. Invalid draws return no interval.

The provider first collects unhealthy services. Only a completed sweep enters the failure loop. It fetches logs and emits the initialization error before marking each failed service, then fails the job step. A nonzero log exit code is ignored here. An exception can leave a prefix marked. Cleanup consults each flag before printing another log.

A finite trace ending in `starting` stays pending. The model assumes that inspect supplied the observed first line and the timer and CLI behaved as recorded. Trace scheduling, any local wait bound and the state of the Docker daemon are outside the proof.
