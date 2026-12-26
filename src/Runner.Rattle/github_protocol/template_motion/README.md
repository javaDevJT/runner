# Cursor movement and explicit skips

A sequence uses one site for each item. A mapping alternates between
its key and value. Each skip requires that exact parent and site. An
expression wrapper is a distinct parent and a missing parent denotes
the root.

Normal advancement can enter a newly opened collection. The bypass
proof shows that a successful skip advances its parent directly for
every child kind, including a nested collection with an unvisited
body. Advancing after a root or an expression child has a different
destination. Internal expansion may consume additional states after
this immediate move.
