# Context transfer between the workflow evaluators

`ConvertData` takes an ordinary dictionary reference. A missing reference
returns null, and an empty dictionary serializes as `{"t":2}`. It can
contain dictionaries of either kind at any depth. A nested case-sensitive
dictionary stays case-sensitive even when it has no pairs.

The model follows one node through the [pipeline converter](../payload/README.md)
and the comparison reader. It checks the kind and comparer for every
input flag, independently of the number of items. It assumes valid
serializer dispatch, successful population and finite numeric primitives.
It does not equate dictionary reference identities across converters.
The modern reader creates a new object, with its own lazy lookup index.
