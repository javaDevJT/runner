# hashFiles helper

Use the Node.js 24 version pinned in [MODULE.bazel](../../../Runner.Rattle/MODULE.bazel). From this directory run the same checks as Runner CI.

```sh
npm ci --ignore-scripts --no-fund --no-audit
npm run format-check
npm run lint
npm test
npm run build
npm run pack
npm audit --omit=dev --audit-level=high
```

Commit the regenerated [bundle](../../layoutbin/hashFiles/index.js) alongside source, manifest and lockfile changes. CI compares the minified ncc output byte for byte. The runner packages this file as `bin/hashFiles/index.js`.

After a dependency upgrade, run `./src/dev.sh layout Release` from the repository root, then run `python3 scripts/check-runner-parity.py --rattle _layout/bin/Runner.Listener --case hash-files`. This exercises wildcard matching, exclusions and empty matches with the packaged helper.
