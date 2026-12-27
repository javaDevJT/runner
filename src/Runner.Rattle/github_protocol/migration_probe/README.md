# Scheduled migration checks

Once a [migration event](../migration_sender/README.md) starts the checker, each iteration waits 100 minutes. Task cancellation while waiting is followed by another token check. Disabled migration skips the credential loads. The call order is baseline credentials, alternate credentials, baseline provider, alternate provider. Non-OAuth pairs and identical absolute addresses skip both providers.

A setup exception ends the task. Once inside the token requests, a fault instead returns to the next iteration, subject to the loop's cancellation check. The two requests share a linked 30-second timeout. A throwing first exchange omits the second. An unusable but normally returned baseline token still permits the second request. Only two usable access tokens can reach [claim comparison](../migration_claims/README.md).

`Sleep` returns control to the loop head. `Fault` means that the outer catch logs an error and returns. The caller supplies credential-loading outcomes, comparison of absolute addresses ignoring case, provider and token results, claim extraction and the cancellation observations. These contracts do not issue requests or inspect secret material.
