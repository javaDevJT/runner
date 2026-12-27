# Reductions before and after an operator

The list starts at the top of the stack. A left-associative operator
reduces eligible operators of equal or higher precedence before it is
pushed. Openers and argument separators block the scan. Negation leaves
a preceding negation pending, and a lookup binds before a preceding
negation. A closing token reduces its own pair after the push.

The proof gives the exact sequence of operator kinds consumed before
the push for every input stack. In particular, any suffix below the
first blocking entry is invisible. The trace assumes lexical validation
and successful reductions. It does not evaluate an operand or recover
from a malformed stack.
