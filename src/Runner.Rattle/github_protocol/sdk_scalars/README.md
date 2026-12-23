# Additional serializer registrations

The [source map](sources.tsv) separates converter selection from service
reachability. A registered converter can be offered to a serializer
without ever handling a runner request.

* The identity type converter splits on the first semicolon with at
  most two nonempty fields. A bad split delegates to its base converter.
  The separate static `FromString` method has a different fallback.
  The caller supplies the split count, UTF-16 lengths and stored type
  after normalization by the case-insensitive identity table.
* The token serializer registers Unix seconds before enum strings.
  The JSON reader accepts null or delegates a string to the decoder.
  A delegated string can still fail validation. The writer passes the
  opaque encoded value through after the base check. The date converter
  uses the observed signed-long conversion and computed maximum epoch
  bound. CLR time arithmetic, date rounding, token encoding, key handling
  and cryptographic operations remain external. The [OAuth contracts](../oauth/README.md)
  cover the runner's separate exchange.
* The SDK's generic patch utility registers a dictionary creator for
  objects and nulls. This utility is separate from the [job request](../queue_patch/README.md)
  update protocol.
* The hook command formatter is local. It sends the four [enum names](../enum_values/README.md)
  to the configured executable through script stdin. It contributes
  no GitHub network operation.
