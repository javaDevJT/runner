# Selecting a Docker API version

The Linux check searches the selected server row for the first match to `\d+\.\d+(\.\d+)?`. The proof assumes Docker's ASCII decimal text. It allows unrelated prefixes, multiple candidates, leading zeroes and further components after the match. Each captured component must fit a nonnegative .NET Int32. A digit run can overflow without forming a complete match. Once a syntactic match is complete, a conversion failure is final.

The optional patch is checked for overflow even though only major and minor affect the 1.35 minimum. A lone extra dot does not start a patch. The [shipping digit and minimum checks](../../container_rules/src/lib.rt) are called with the actual byte and component values. The minimum is equivalent to the [original decision](../container_setup/README.md) for every parsed major and minor, regardless of the client version.

Unicode decimal characters, invoking the Docker executable and faithfully supplying stdout in order are caller boundaries. These examples test the token scanner independently of the probe order and CLI output selection.
