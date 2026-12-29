# Docker display and network names

The image sanitizer runs before the alias and suffix are added. Its digit rule depends on the length of the accepted output, so neither leading digits nor punctuation unlock later digits. The [loop proof](proofs/Invariants.antt) carries the exact output prefix into the remaining traversal. The accepted alphabet is ASCII. Discarding all non-ASCII UTF-8 bytes preserves the result of discarding the corresponding UTF-16 code units in the pinned routine.

A job or service prepends the original container alias and an underscore. A standalone container action omits both. Both append an underscore and six characters from a newly formatted GUID. A direct job network has its own name, with the full GUID after `github_network_`. The [runner label](../docker_ownership/README.md) is independent of these per-job names.

Inputs are decoded strings after image selection. The observed suffix and network nonce are separate parameters. GUID generation, uniqueness, Docker validation of names and resource ownership remain outside this contract.
