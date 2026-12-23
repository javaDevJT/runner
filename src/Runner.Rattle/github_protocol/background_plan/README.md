# Background step control records

[JobExtension](sources.tsv) builds two views. The timeline stores a control's **external IDs**, while the coordinator looks up running steps by their **original context names**. The case-insensitive table in this proof takes representatives of the supplied OrdinalIgnoreCase equivalence classes. Keep the original names for runtime lookup.

A control takes a literal display token first. An empty token is present. The fallbacks are the display name, step name and control type. An ordinary [action label](../step_names/README.md) has different precedence.

| Request | Timeline target field |
| --- | --- |
| Wait or cancel with no IDs | Omitted |
| Wait or cancel with only unknown names | Present empty array |
| Repeated name | One external ID for each occurrence. Latest matching declaration wins |
| Wait-all | All background external IDs in declaration order, including prior declarations of a repeated name. Omit the field on an empty prefix |
| Implicit wait-all | Only uncovered IDs from the final unique-key dictionary. A fully covered job gets no implicit step |

The [Linux record validator](../../record_rules/src/lib.rt) checks a dashed GUID before the model converts it to lowercase compact form. Coverage includes requested names even if they have no external ID yet. A wait-all additionally covers the keys declared so far. The model assumes the final dictionary and coverage set are provided in enumeration order. Mapping names and building the timeline do not prove the later control was executed.
