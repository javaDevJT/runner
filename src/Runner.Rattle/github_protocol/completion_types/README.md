# Typed completion stops on the legacy connection

The outer catch clauses see a reconstructed exception. The inputs are
the raw case-sensitive type key and a resolved, ASCII-lowercase local
SDK name without assembly qualification. The [shared type-key table](../exception_keys/README.md)
takes precedence for both calls. A key matching a class's short name
alone cannot impersonate that class here.

| Caller | Exceptions ending retries | Caller result |
| --- | --- | --- |
| RaisePlanEvent | Orchestration plan missing, inaccessible or terminated | Failed |
| FinishAgentRequest | Agent job missing or its token expired | Return normally |

A missing orchestration job on the Run Service belongs to a different
loop. A generic error from either legacy call still gets the final
five-second wait. The enum label `Transient` denotes the catch-all
branch. It says nothing about whether a later request can succeed.

Two v14 attributes specify the same plan-not-found name. A resolved
TaskOrchestrationPlanNotFoundException ends event retries. A resolved
InvalidLicenseHubException is its sibling and takes the generic path.
Both attributes have the same upper version bound. The collision
proof runs both lookup steps in either order and shows that the
first match decides. Assembly enumeration order remains an input.

The Linux adapter resolves the ambiguous alias to its same-name
class, the first declaration in the pinned file. An explicit local
InvalidLicenseHubException remains a generic failure. The checks use
names as inert data and never load a CLR type.
