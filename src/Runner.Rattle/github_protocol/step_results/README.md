# Step outcome and conclusion

A failed step is the only one that evaluates `continue-on-error`. The `continued` result records evaluation, permission to continue and an evaluation error, in that order. A permitted failure keeps the original failure in `outcome` and changes `conclusion` to success. A thrown evaluation reports an error and retains failure.

Without an explicit outcome the expression uses the result. Without either, it uses success. The [conversion](sources.tsv) only accepts four action results, with `cancelled` spelled using two Ls. Neither `SucceededWithIssues` nor `Abandoned` is a valid action result. A bad outcome stops both writes. A bad conclusion can leave a successfully written outcome. Hidden contexts skip both conversions.

The [normalized decision](../job_outcomes/README.md) connects the port's process exit, cancellation, skip and continuation decisions to the expression labels. A [reported step](../publication/README.md) has its own wire representation.
