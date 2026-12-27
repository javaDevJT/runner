# Job dictionary initialization

The worker builds a new ordinary `job` dictionary. Missing and null inputs
yield an empty dictionary. Other non-dictionary values and the distinct
case-sensitive dictionary type fail the type assertion. A successful copy
retains every value, including unknown fields and the original handles
for nested objects.

[Dictionary assignments](../step_dictionary/README.md) carry the spelling
ID, case-insensitive equality class and value handle. In the status model
the canonical spelling and class of `status` are both zero. A missing
label represents setup before StepsRunner starts. A provided label writes
to the original slot or appends it. No getter prepopulates any workflow
field, the check run number, services or container.

For the typed getters a handle represents a CLR double or the string
returned by StringContextData.Value. Null, absence and wrong kinds give
no result. Empty strings and zero retain their handles. The external
dictionary lookup determines which member the getter receives. The worker
uses the repository and SHA getters when resolving reusable workflow
actions. A null getter result does not delete the raw member.
