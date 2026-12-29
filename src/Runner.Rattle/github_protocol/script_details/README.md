# Displaying script steps and job hooks

The script handler overrides the common [action printer](../action_details/README.md).
A hook has no action reference. Its path key must exist, and the
printed path is enclosed in single quotes. Even the completed hook
uses this branch. A script action selects the [first line](../script_title/README.md)
and the [colored script](../script_body/README.md). The third case
throws before printing any header.

The displayed shell is independent of the actual invocation. A host
step may display a resolved bash path with arguments selected for
the default name `sh`. For the container the display probe is skipped.
[Shell selection](../script_policy/README.md) provides the fallback
command. Inputs are the parsed shell and completed argument format.

A shell failure after the script heading bypasses the end marker.
The tail assumes the previous writes returned normally. No hook path,
script, argument or environment value is read from a machine.
