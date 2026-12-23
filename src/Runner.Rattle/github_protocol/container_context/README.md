# Docker context publication

A running job container publishes its ID after reading the image environment. The first exact `PATH=` entry selects the runtime path. An empty value stops the search, and a second equals sign remains part of the value. The path belongs to the container runtime. The job context fields are `network` and `id`.

A direct service publishes a dictionary with `id`, `ports` and `network`. For each [parsed port line](../docker_ports/README.md), `ports` maps the container port to the host port as text. A later UDP binding may replace the TCP binding of the same port without moving the key. A nonmatching line makes no change. The entire projection from UTF-16 lines to the ordered dictionary is proved together.

The service dictionary itself is written at the alias in `job.services`. Each row carries an alias spelling handle, its case-insensitive equivalence class and the service dictionary handle. A repeated alias keeps the original spelling and position. The direct provider publishes each service before starting health checks. The [hook path](../hook_context/README.md) uses a separate reply and publication rule.

The production CLI reader currently accepts additional malformed port lines and reads ports after waiting for service health. The original provider and this proof read ports during each successful service start. The proof assumes the CLI delivered its lines and context writes completed successfully.
