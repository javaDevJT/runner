# VSS reconnect identity

A previously assigned authenticated user triggers a comparison before
the provider replaces its identities. A null incoming user then fails
at descriptor access. Null descriptors on two nonnull users can still
compare equal by reference. A mismatch is an authentication error.

For different nonnull descriptors the normal rule is that both type
and identifier compare equal ignoring case. The SDK treats the type
names `System:ServicePrincipal` and
`Microsoft.IdentityModel.Claims.ClaimsIdentity` as compatible.
It still checks their identifiers. The separate
`System.Security.Claims.ClaimsIdentity` spelling has no such alias
in this comparer.

The caller provides the descriptor references, normalization and
ordinal case comparisons. For the two ASCII names it provides their
lowercase forms. Type codes other than 1 and 2 cannot authorize an
alias. The actual identifier values stay outside the proof.
