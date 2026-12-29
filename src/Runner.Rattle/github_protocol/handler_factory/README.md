# SDK defaults and per-connection overrides

The timeout in the settings constructor, the timeout copied from an
existing instance, and the timeout applied by the runner factory are
distinct. The debug constructor accepts a parsed number of seconds as
given. Both runner factories set a fresh timeout and retry count after
cloning. The [transport policies](../transport/README.md) supply their
range checks. An explicit timeout of 17 seconds survives an absent
environment override. A parsed negative override selects 100 seconds.

The clone contracts track session identity by an opaque label and
configuration presence by flags. The callbacks of the two default
settings objects are updated together. An invocation that skips the
assignment leaves both unchanged. The flags record presence only.
They reveal no callback contents or credentials.

The caller supplies integer parse results and a whole-second explicit
timeout. Application of copied settings to a real network handler is
outside these contracts.
