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

After a dependency upgrade, rebuild the runner archive and run `./scripts/check-runner-baseline.sh --case hash-files` from the repository root. This exercises wildcard matching, exclusions and empty matches on both the original and Rattle runners.
