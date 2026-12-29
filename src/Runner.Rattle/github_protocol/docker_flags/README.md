# Docker environment options

The ordered list covers the environment portion of the runner's direct Docker command. Every row passes through the [option escaper](../docker_option/README.md) first. The generated assignments from [the host environment policy](../job_proxy/README.md) follow those rows. Only an exact `CI` key suppresses the final default, even when its value is empty. The generated `GITHUB_ACTIONS=true` always follows the user fields.

The [proof](proofs/Lib.antt) distinguishes creation of job and service containers from invocation of a Docker action. At the reference action boundary, the command requests values by name and the child environment supplies them. Creation includes nonempty values in the option text. This is a model of the reference command builder. The Linux adapter limits what it puts on the command line.

Inputs are the Linux dictionary entries in enumeration order. The proof stops at option fragments before the final space join. It does not infer how a later command-line parser, a remote daemon or a user hook handles the result.
