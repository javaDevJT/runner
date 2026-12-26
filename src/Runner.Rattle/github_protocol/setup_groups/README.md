# Token permissions and workflow inputs

These groups differ in how they handle bad data.

* A nonempty token permissions value triggers the heading before JSON
  conversion. An exception during conversion or enumeration requests
  a diagnostic and leaves the group without an end line. Initialization
  continues. A successful empty dictionary still closes the group.
* The presence of the workflow path key gates the input lookup. A
  missing context fails at that lookup. With a context, an absent
  input member skips the group. A supplied null or a context
  other than an ordinary dictionary fails setup. This includes an exact
  dictionary, even if it contains no entries. A valid empty dictionary
  emits neither marker.

The input proof reuses the [dictionary tag interpretation](../expression_dictionary/README.md)
on decoded objects. The caller supplies key presence, dictionary size,
interpolated text, enumeration order and permission conversion results.
Unknown tags may already fail in the message reader. The strings describe
unmasked output requests. Masking and error-message policy still apply
before publishing. No credential value is needed for the proofs.
