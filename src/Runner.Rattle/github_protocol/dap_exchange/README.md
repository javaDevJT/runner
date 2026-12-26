# Correlating debugger requests and replies

[The two frame readers](../dap_frames/README.md) supply a UTF-8 message
for JSON parsing. The [request router](sources.tsv) ignores null and
non-request messages. It accepts ASCII case variants of the type
`request`, but command dispatch compares exactly. The `command` table
includes twenty cases, including five that deliberately return errors.
The [diagnostic decisions](../diagnostics/README.md) specify which replies
succeed unconditionally and which use an observed handler result.

Initialization replies advertise all 21 capability flags. The field
contract composes [the sender's declaration](../dap_fields/README.md)
with that value. Only configurationDone, evaluate-for-hover and
completions are true. False is a value and survives null omission.
The singular spelling `supportTerminateDebuggee` is intentional.

Every response copies the original command and inbound sequence when
present. The envelope has an independent outbound sequence. The send
lock protects the stream check, increment and write. An absent stream
does not consume an ordinal. A failure after assignment does. The
ordinal calculation assumes a session within the signed Int32 range.

A normal initialize handler schedules an initialized event after its
response attempt. ConfigurationDone tries the console welcome once.
An explicitly empty override suppresses the text. A custom message goes
through the worker's masking and console sanitization. A handler exception
after parsing yields a correlated error response. These decisions do
not prove stream delivery, debugger execution, masking completeness or
global ordering between concurrent senders.
