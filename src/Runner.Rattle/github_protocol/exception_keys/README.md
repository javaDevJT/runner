# Exception keys and SDK class names

The [source guard](../sdk_errors.py) reads the SDK at the pinned revision.
It does not load the assemblies. The [class table](classes.tsv) records
223 declared SDK exception classes, their resolved parent, the 611 declared
constructors and the five declared custom data properties. The ten classes
outside the VSS hierarchy include broker exceptions. The table describes
classes declared under `src/Sdk`. It cannot enumerate arbitrary external
assemblies or promise that a constructor will succeed.

The [translation table](mappings.tsv) distinguishes two kinds of identifiers.

* The wire `TypeKey` is a case-sensitive dictionary key. File Container has
  12 local keys. Location has six. A miss falls back to the one shared key,
  `VssAccessCheckException`. The other clients go straight to that dictionary.
  The name `TaskAgentNotFoundException` alone is insufficient as a key.
* An attribute supplies a legacy assembly-qualified `TypeName`. The 128
  attributes describe 125 distinct names. The attribute's separate key
  does not add another client translation. A direct type lookup can succeed
  before the attribute cache is consulted.

The [dictionary equations](specs/Lib.antt) are checked against the class
and translation tables. The [implementation](src/lib.rt) is checked against
those equations. The attribute cache is modeled one eligible entry at a
time. A miss initiates a scan of previously unseen assemblies. The major
version must match and the public key token must match the executing or
test assembly. An incomplete type enumeration can contribute the non-null
types. Assembly availability and reflection order are observations.

For a given old name, a new owner replaces the previous one only if its
exclusive maximum version is greater. All the declarations at this revision
use the two-component bound 3.0. Three names have ties.

| Legacy class name | Possible owners in enumeration order |
| --- | --- |
| TaskJsonNotFoundException | InvalidBuildContributionsTarget or TaskJsonNotFoundException |
| TaskDefinitionExistsException | TaskDefinitionExistsException or TaskDefinitionExistsWithHigherVersionException |
| TaskOrchestrationPlanNotFoundException | TaskOrchestrationPlanNotFoundException or InvalidLicenseHubException |

The [order proofs](proofs/Lib.antt) keep the first observed owner on a tie.
They do not infer runtime enumeration order from how the table is printed.
