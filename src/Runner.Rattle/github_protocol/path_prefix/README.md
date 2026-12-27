# Applying PATH on Linux

Three callers consume the [same sequence of additions](../path_history/README.md).

* With no additions the host handler leaves the environment alone. Otherwise it selects the first non-null value among the runtime job variable, handler environment and process PATH, falling back to empty. A present empty value wins. Runtime variables ignore case, while the Linux task environment uses the exact key.
* A shell search uses the process PATH. An existing fully qualified file can bypass this search. Segment expansion and directory enumeration occur later.
* Direct `docker exec` puts the prefix before the container runtime PATH in an explicit final PATH option. A container hook instead receives the reversed entries and environment separately. The host script that runs the hook has its own process environment.

For host child and shell search, `PathUtil` keeps a current value that starts with the complete prefix followed by a colon. An exact match without that colon gets prefixed again. The comparison is ordinal on Linux. With a prefix of `A`, a host PATH of `A:B` stays `A:B`, a host PATH of `A` becomes `A:A` and an image PATH of `A:B` becomes `A:A:B`.

The script, Node and plugin handlers call the shared helper. Container actions use their own setup. These are values at the indicated calls, before later environment overrides, serialization or executable lookup.
