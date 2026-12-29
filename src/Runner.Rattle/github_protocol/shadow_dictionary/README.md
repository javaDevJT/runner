# Evaluated dictionaries

The workflow wrapper compares step environments and inputs, job outputs,
run defaults and the environment inside a container declaration.

* Missing and empty dictionaries differ.
* Two concrete dictionaries must have equal comparer objects even if
  both are empty. Two `IDictionary` implementations need not both
  support the concrete comparer check.
* Counts must match. Each old key is looked up in the new result. A
  matched null differs from a missing key, and non-null strings use
  ordinal equality. Pair order is immaterial.

The model uses key classes under the newer dictionary's own comparer.
The list implementation of lookup assumes a materialized target with
at most one stored slot per such class. Value IDs encode exact string
equality. Comparer identity and successful enumeration are inputs.
The model emits no keys or values.
