# Publishing job containers and services

Direct Docker sets the network as soon as it creates it, even with only
services. A job container gets its ID in the context after Docker inspect
returns. The prepare hook uses the opposite order. It can supply either
field or neither. A services-only prepare which supplies job metadata
can write the first field before failing to update the missing job object.
The [hook side effects](../hook_context/README.md) identify this prefix.

An untouched `container` or `services` attribute stays as received, even
if it is absent or its value has the wrong type. Access reuses only an
ordinary dictionary. The distinct case-sensitive dictionary, null and
other values give way to a fresh dictionary. A missing alias is checked
at the index setter after the services getter. The model distinguishes
that attempted assignment from no services at all.

Each row has a spelling ID, an ordinal-ignore-case class ID and an
opaque value handle. The canonical `id` and `network` keys have IDs 1 and
2 respectively. Other spellings in the same classes carry different
spelling IDs. A present empty string still participates. The contracts
derive each final ordered table directly from the source assignments and
link the two production selectors to that result. Input rows for services
represent the completed [service objects](../service_object/README.md)
in publication order. The model tracks visible writes. The caller decides
whether a setup error prevents later observation.
