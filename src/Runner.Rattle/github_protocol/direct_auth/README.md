# Choosing the token for a direct request

Give each input a distinct value when reviewing a change. A bearer scheme
alone does not identify the issuer. The broker and Acquire use the active
runner credential. The job connection supplies Renew, Complete, launch
resolution, Results and the broker connectivity probe. The two immediate
worker probes pass an empty token. Only the service-directed check supplies
the endpoint token to the HTTP helper.

An action archive has a separate chain. The worker starts the GitHub context
with `system.github.token` and then overlays supplied context keys. Pass the
resulting `github.token` as the fallback for an empty action-specific token.
[The archive selector](../job_access/README.md) determines whether to send a
bearer value or register the Basic encoding for masking. The theorem checks
the Basic input before encoding, including the prefix. It never uses the
system endpoint token to fill an absent GitHub token.

The role selector deliberately leaves the archive and proxy branches to
their own inputs. A signed blob operation keeps the signed query and omits
the Authorization field. The proxy credentials belong to the CONNECT
request. The PAT belongs to the HTTPS request inside the tunnel. Inputs are
the chosen values after endpoint discovery, variable expansion and parsing.
This contract does not grant permission to contact an arbitrary host.
