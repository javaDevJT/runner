# Docker probe order and stdout

This check runs after the [job and service setup](../container_setup/README.md) chose direct Docker and registered its cleanup step. A [cgroup error or match](../docker_cgroup/README.md) stops initialization before either command.

After a successful server command, the first nonempty stdout row is required. A whitespace-only row counts. A failing server command has no selected row. The client command must succeed, even for a malformed server row. Its own version string can be absent. At the pinned revision both null checks and both [API comparisons](../docker_version/README.md) use the server row. The universal `client_independent` proof allows any client transcript after success.

Each row contains a stderr flag and a line stripped of the CR, LF or CRLF terminator. Assignment to the right stream and line framing are caller responsibilities. The result includes both selected texts, including the optional client text that can appear in the original log. Process callbacks, exact log wording and buffering remain outside the decision.
