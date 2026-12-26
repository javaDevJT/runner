# Linux process proxy environment

The runner chooses a spelling before it trims either proxy address. A lowercase value containing only spaces can shadow a nonempty uppercase value. A null or empty lowercase value falls back to uppercase. The bypass list retains its original text. Only the split entries are trimmed.

The constructor exits before bypass processing when both trimmed addresses are empty. If either is nonempty, it still processes the bypass list when both URI parses subsequently fail. For an accepted URI the runner writes its original spelling to both environment keys, uppercase first. If the address is rejected it leaves the process variables in place. These facts matter to tools inheriting the environment.

The `absolute` and `prefixed` parameters record the platform parser's verdicts. They are independent logical inputs, including combinations the platform may never return. In particular, an absolute-URI test is different from requiring a known HTTP scheme. The prefix test runs only after failure and uses case-sensitive ordinal comparison. Unicode trimming, direct environment access and URI parsing are supplied by the host.

The three `*_names` theorems check the spelling and order against [container defaults](../job_proxy/README.md). The [runner identity](../identity/README.md) includes `HttpProxyConfigured/True` if an address survived parsing, even if the individual request later bypasses that proxy.
