# Job mount selection

The [C# job table](../job_mounts/README.md) searches workflow, home,
work, tools and externals. Work wins when a tools directory is nested
under it. The Linux implementation also binds its private temporary
directory at `/__w/_temp`. That entry comes after workflow and home
and before the three original work roots. With no private-temp match
the ordinary priority is preserved for every combination.

The [native selector](../../container_rules/src/lib.rt) takes six booleans
in a different order. A slot is an index in that input list. The lookup
contract checks all six [directory comparisons](../action_mounts/README.md)
on the supplied bytes and relates the returned index to those exact
results. Applying a slot substitutes the corresponding target only at
an exact root or a slash descendant. The caller routes a miss back to
the original value and supplies the root for the returned slot.

The path model uses nonempty Linux roots and byte comparison. For
ordinary ASCII directory names this covers the comparisons in the
pinned runner. Culture-specific prefix matches, filesystem aliases and
resolution of symbolic links require separate observations.
