# Checkout server and origin

The v1.0 built-in reads `github.server_url`. It discards the path,
query, user information and fragment, then reconstructs the scheme,
host and optional nondefault port. An absent or empty server selects
the public URL. v1.1 uses the public URL even with a configured server.

The caller supplies .NET URI parsing, component spelling, decimal port
rendering, well-formedness and equality. The result models the text
passed to the repository URI constructor. The Git remote uses its
eventual `AbsoluteUri`, which can normalize that text. The provider
passes the original full name after validating two nonempty slash
segments. It never joins the split segments to produce the URL.

A missing Git directory bypasses the lookup. Count nonempty stdout
lines from `git config --get remote.origin.url` after command
completion. Stderr goes to the plugin output stream. More than one
nonempty line prevents reuse even if the URLs are identical.
