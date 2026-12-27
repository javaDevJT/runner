# JavaScript action connectivity

Use the bundled runtime to reproduce a JavaScript action's HTTPS connection from the runner host.

```sh
./externals/node24/bin/node -e 'fetch(process.argv[1]).then(r => console.log(r.status)).catch(e => { console.error(e); process.exitCode = 1 })' \
  https://api.github.com/
```

Replace the URL with the endpoint the action is trying to reach. For actions that run inside job containers, use the same container environment as the action. See [network troubleshooting](network.md) and [TLS certificates](sslcert.md).
