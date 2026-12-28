# Response ownership and the unauthorized exception

A VSS denial rechecks the challenge. If it still applies, the handler builds an unauthorized message, disposes the response, logs and throws. A surviving provider contributes its credential type to the exception metadata. Raw makes this decision only for a final 401 and omits credential metadata. A final raw 407 still belongs to the caller.

For VSS, a present `X-TFS-ServiceError` selects the first value for the [URL decoder](../service_error/README.md). Null, empty and missing values have different outcomes. `Unused` means the localized message based on the request authority, `Null` means no first element, and `Text` carries decoder segments. Raw always chooses the authority. This occurs before the separate [SDK response error path](../vss_failure/README.md).

The release rule starts with a received response. After successful refresh the loop disposes it on entry to the next attempt. A fault in validation or refresh can leave the loop before that point. `Interrupted` records that no explicit handler disposal was reached in that path. It makes no claim about cleanup by the transport or process. The rule assumes message construction and the disposal calls themselves return normally.
