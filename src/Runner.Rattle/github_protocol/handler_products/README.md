# User-agent ordering

The runner constructs two SDK default product lists. Each starts with
all additional products and the sanitized OS comment in order.
Existing defaults are considered next. Only this latter stage checks
for an identical value in the growing list. Repeated additional
products can therefore survive in settings.

A new request instead starts with its own products and adds missing
configured values. The theorem equates the two membership rules on
arbitrary prefixes and suffixes, and proves that splitting the
candidate sequence preserves the result.

Inputs are opaque equality labels for complete ProductInfoHeaderValue
instances. This isolates ordering from string parsing and product
construction. The [identity contracts](../identity/README.md) cover
other origins whose duplicate rules differ.
