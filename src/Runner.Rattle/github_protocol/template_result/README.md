# Converting the expression result

A raw template token can carry information that canonicalization
would lose. A raw literal takes priority, including during mapping-key
conversion. A primitive null becomes a real null literal for a value
and empty text for a key. A nonprimitive key records a diagnostic
and retains the original expression spelling.

Existing collections can be reused. If the reader must enumerate a
new result it tries the object interface before the array interface.
Here the output describes the route after successful enumeration.
Exceptions, including failures in child conversion or memory charging,
go to the expression's caller.

An insertion expects a mapping. Returning a different kind reports
the mismatch and supplies an empty mapping. Throwing an exception
leaves no mapping result.
