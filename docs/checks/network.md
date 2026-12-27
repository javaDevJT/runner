# Runner network troubleshooting

Run the [API connectivity check](actions.md) on the runner host under the service account. This exercises the same HTTP client the runner uses for registration and job requests.

- If the API host cannot be resolved, compare the host resolver configuration with the service account's environment.
- If the connection times out, check whether the service account receives its proxy environment and can reach the configured GitHub host.
- If TLS verification fails, [install the CA certificate](sslcert.md) on the runner host.
- If registration succeeds but checkout or JavaScript actions fail to connect, test [Git](git.md) or [Node.js](nodejs.md) separately.
