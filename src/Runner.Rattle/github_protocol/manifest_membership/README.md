# Handler candidates for a runs property

The production selector decides whether a field belongs to a given action handler. The independent theorem uses [the declared properties](../template_properties/README.md) in the pinned action schema. It covers all six handler tags and all fifteen field tags, including unknown fields and missing or unknown handlers. Each field round-trips through its canonical spelling, using an empty key for the invalid tag. For an arbitrary string, the parsed tag is supplied by the [checked key selector](../manifest_keys/README.md).

A rejected candidate stays rejected. On a hit the reader keeps the surviving owners. When no owner declares the next literal name, the original reader records the error, skips its value and keeps the old list for later diagnostics. The intersection here is the proposed update before that check.

Membership concerns structural properties. The selected `using` value is interpreted later. A field can therefore be present in a structurally valid mapping without making its eventual handler viable.
