# Debugger display names

Predictions use `post:` followed by the host's GUID in lowercase, unhyphenated N format. The [post step claimant](../dap_predict/README.md) uses the same key. A pre-stage action loses one ASCII case-insensitive `Pre ` prefix. An initially empty display name becomes `step`, while an empty remainder stays empty. The source renderer quotes the resulting `Post ` name.

Thread and frame labels depend on presence. An empty current step name is different from a missing name. History has no default name or running indicator. A present result uses the enum's display spelling. The host supplies the masker result on the fully decorated string. The static idle, completion and context-free thread labels bypass masking.
