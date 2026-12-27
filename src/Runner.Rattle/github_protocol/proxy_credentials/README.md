# Proxy credential ownership

This model starts with the platform's unescaped URI user information. The [two-field parser](../split_pair/README.md) discards empty fields until it finds the second field, then keeps the rest of the text. A single nonempty component is always the username.

Each nonempty credential triggers a Basic cache update under that URI. The HTTP update comes first. The proof takes cache-key equality as an input, leaving URI comparison and lookup to the platform. Host setup registers nonempty passwords for masking. These rules establish the registration decision and cache precedence. They do not prove that every representation is redacted in the final logs.

The diagnostic wrappers select the proxy by destination but select the two credential fields independently. The HTTP username and password each win when present. An HTTP username with no password can be paired with the HTTPS password. This source behavior is recorded to make it visible in review. It is unsuitable as a general rule for forwarding credentials to a new destination.
