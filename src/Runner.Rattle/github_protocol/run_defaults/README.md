# Job defaults in the order sent

Each job defaults token must be a mapping. The two key searches in
JobExtension both stop at the first string key equal to `run` ignoring
case. An invalid key before that match fails. A malformed later key is
never demanded by this search. The token number identifies the value
for the chosen row. `candidate` calls the runner's ASCII comparison for
the protocol keyword. `first` consumes the resulting observations.

On a match the runner replaces the whole run dictionary, even if the
new mapping omits the key being projected. Both template evaluators
require string keys and values after evaluation. A null result does
not provide a dictionary to enumerate. A failed evaluation stops job
setup. An unmatched layer does not evaluate a run value.

The mapping argument to `apply` represents entries delivered by the
evaluator for the selected token. The hit bit is equality to one
requested key under its case-insensitive comparer. Of entries that
reach dictionary assignment the last at that key wins. Only then are
empty values discarded. A string of spaces survives. This does not
assume duplicate YAML keys survive an earlier schema check.
