# The ps fallback

The Linux reference worker uses `ps` only if the procfs directory is
absent. It joins nonempty stdout rows with spaces after a zero exit.
The search uses the first ordinal occurrence of the marker name, even
inside another argument. It skips one additional UTF-16 unit without
checking for an equals sign. A name at the very end can therefore make
the substring operation fail.

The first ASCII space truncates the suffix only at a **positive** offset.
A leading space preserves the whole suffix. Tabs remain part of the text.
These contracts cover code units even when skipping one leaves a split
surrogate. The worker catches inspection exceptions and continues.

The strings here are synthetic inputs to a reference model. No proof
requests process inspection or endorses treating command text as evidence
of local process ownership.
