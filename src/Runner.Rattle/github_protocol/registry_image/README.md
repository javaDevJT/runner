# Registry name and credential selection

The source [Docker utility](sources.tsv) splits the image on every slash, keeping empty components. Two fields make the first a registry only when it contains a dot or colon. Three or more fields always select the first. A tag on the last field does not qualify a two-field name. These decisions precede Docker's own validation.

The local [materialized job container reader](../../src/job_containers.rt) also treats the exact two-field prefix `localhost` as a server. It uses the Docker Hub configuration URL for the default registry. The source instead passes an empty registry argument to Docker in both cases. The proof applies the production [registry predicate](../../registry_rules/src/lib.rt) to both derived values and requires the same token eligibility for every input.

The fallback needs a hosted server, exactly `ghcr.io` or `containers.pkg.github.com` ignoring ASCII case and both explicit identity fields empty. A user-only or password-only value keeps the supplied selection, then the login rule declines the partial pair. An eligible fallback attempts to use both the actor and token together. The proof covers selection, separately from the local reader's validation of the credential object and the login transport.

Image bytes represent the evaluated Linux image. Delimiters are ASCII and no Unicode normalization occurs. A chosen configuration key is not a claim that Docker accepts the name or contacts that registry.
