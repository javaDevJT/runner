# Delegated Git command lines

GitCliManager builds a single argument string for the Git executable.
These functions cover the fetch, LFS and submodule commands used for
GitHub checkout, and the no-tags and LFS pull variants exposed by the
manager. Providers invoke tagged fetch. LFS fetch always says `origin`.

The manager passes the same environment and repository working directory
to the invoker, allows nonzero exits and logs the assembled command
through the plugin. The value can include a credential prefix. The
proof names its position and makes no claim of safe logging, transport
delivery, Git parsing, proxy selection or secret redaction.

Inputs represent canonical command fields with no outer whitespace.
The caller supplies the joined nonempty refspecs and the decimal text
corresponding to a positive Int32 depth. The proof covers separators and
ordering, including trimming the outer separator for missing optional
fields. It leaves arbitrary .NET whitespace trimming and process argument
splitting to their adapters.
