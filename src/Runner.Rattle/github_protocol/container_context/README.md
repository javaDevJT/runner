# Docker context publication

A running job container publishes its ID after reading the image environment. The first exact `PATH=` entry selects the runtime path. An empty value stops the search, and a second equals sign remains part of the value. The path belongs to the container runtime. The job context fields are `network` and `id`.

A direct service publishes a dictionary with `id`, `ports` and `network`. For each [parsed port line](../docker_ports/README.md), `ports` maps the container port to the host port as text. A later UDP binding may replace the TCP binding of the same port without moving the key. A nonmatching line makes no change. The entire projection from UTF-16 lines to the ordered dictionary is proved together.

The service dictionary itself is written at the alias in `job.services`. Each row carries an alias spelling handle, its case-insensitive equivalence class and the service dictionary handle. A repeated alias keeps the original spelling and position. The direct provider publishes each service before starting health checks. The [hook path](../hook_context/README.md) uses a separate reply and publication rule.

The [production CLI reader](../../src/job_containers.rt) reads ports during each successful service start, before the health sweep. The [production component checks](../service_policy/README.md) assume ASCII decimals and protocol words. The source projection takes category observations for other UTF-16 units. The proof assumes the CLI delivered its lines and context writes completed successfully.
