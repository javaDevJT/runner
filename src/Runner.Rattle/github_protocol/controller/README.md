# Proving the listener and Results policies against C#

These functions call [policy](../../policy/src/lib.rt) and
[wire_rules](../../wire_rules/src/lib.rt) directly. Independent contracts
give a future implementation the freedom to change how it selects a result.
They preserve the decisions visible to GitHub or to a supervisor.

A successful broker reply ignores the error body. On a failed reply, only
the exact source `actions-broker-listener` qualifies. One classification
covers both poll and acknowledgement. A session expiry affects the poll,
a vanished assignment affects acknowledgement, and a removed runner
affects both (BrokerHttpClient.cs:116-136,271-305). Version denial on the
legacy route instead depends on the typed error and its numeric code.
The special exit requires the administrator's opt-in.

The hosted report setting implies a one-shot listener. If there is an
outcome, it maps to process codes 100 through 105. A missing completion
and an ephemeral acknowledgement for a vanished job take different exits
(Runner.Listener/Runner.cs:586-624,710-728). The cleanup decision here
identifies an eligible deletion and whether its failure can escape.
[Lifecycle](../lifecycle/README.md) handles the enclosing cleanup and
restart. [Handshake](../handshake/README.md) describes the distinction
between exact and folded message tags.

The Results checks start with an SDK value and exercise the production
mapping on its canonical normalized name. The wire format contains
integers. Missing state means pending, while missing conclusion remains
unspecified (ResultsHttpClient.cs:518-582). The proofs do not assume
that arbitrary received JSON has already been decoded correctly.

See the [obligation index](sources.tsv) and [equations](specs/Lib.antt).
