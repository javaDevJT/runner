# Remote ref spelling and fetch inputs

The provider always starts with the forced heads refspec. A local
or already-remote pull ref adds a second forced source and destination
pair and ignores a supplied version for checkout. Without a version,
empty and bare master inputs use the origin namespace. Other unqualified
branches keep their original spelling.

`kind` handles known ASCII prefixes and the special bare name.
`mapped` consumes that class and the same original bytes. The full
`target` and `refspecs` functions enforce that connection and use
the [ordinal replacement](../checkout_pull/README.md) for local pull
refs. An uppercase prefix can be recognized and still pass through
unchanged. The provider's strings precede Git validation, quoting and
actual ref resolution.
