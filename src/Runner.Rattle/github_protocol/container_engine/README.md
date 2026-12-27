# Direct Docker startup

After the [compatibility checks](../container_setup/README.md), the provider queries stale containers by the instance label, attempts removals and prunes stale networks. Nonzero removal and prune statuses warn. A failed network creation aborts. A successful creation publishes the job network before the first row receives it.

`initialize` tracks the handles assigned to that network and the handles whose setup reached context publication. The first failed start prevents all later starts and health checks. Each row's Boolean describes completion through publication. It includes the effects of pull, start and the job or service inspection used to populate its context. The final trace assumes normal diagnostic output and no later failure after publication.

After a successful start the first nonempty running-state row must start with the container ID. A missing match prompts a second listing and a log request. The try block catches exceptions, so this diagnostic branch cannot veto publication. The proof keeps the warnings separate from failures of creation or startup.

The exit policy applies to returned codes. An exception during a command can escape unless the caller catches it. This specification describes the original worker's decisions. It performs no container or network operations.
