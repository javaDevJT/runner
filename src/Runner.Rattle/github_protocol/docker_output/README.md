# Docker creation and startup

The list-returning overload used by `docker create` logs nonempty rows from either stream and stores only stdout. The reader keeps the first stored line as the container identifier. The [proofs](proofs/Lib.antt) cover leading stderr, empty stdout, a whitespace-only row and arbitrary tails.

A nonzero create status prevents assignment even when stdout contains an identifier. After assignment, a nonzero start status stops setup with that identifier still available. The [container engine](../container_engine/README.md) models later inspection, readiness and cleanup outcomes.

Inputs are rows after process decoding and delimiter removal. Null data and empty strings share the empty case. Display and collection decisions are distinct. This contract stops at the value passed to `DockerStart`. Argument trimming, process execution, identifier validity and the behavior of a real daemon are outside the proof.
