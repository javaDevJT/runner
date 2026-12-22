# TLS certificates on Linux

Install the trusted certificate authority provided by your GitHub Enterprise Server or network administrator in the Linux distribution's CA store. Run the [runner connectivity check](actions.md) after refreshing the store.

The native runner makes HTTPS requests through curl. If the service account uses a dedicated CA bundle, set `CURL_CA_BUNDLE` to its absolute path in the listener's environment. Git checkout and JavaScript actions can have separate trust settings. Give JavaScript actions an additional PEM CA bundle through `NODE_EXTRA_CA_CERTS` when your deployment requires it.
