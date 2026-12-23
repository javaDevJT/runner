#!/usr/bin/env python3
"""Fast offline controls for the protocol inventory and proof rejection checker."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

import adjacent
import callbacks
import check
import dto
import member_scope
import negative
import schema
import surface
import upstream
import vss
import vss_payload
import wire

ROOT = check.ROOT
GUIDE = ROOT.parents[2] / "docs" / "runner-github-protocol.md"
PROBE = "src/Runner.Listener/Probe.cs"


class Scratch(unittest.TestCase):
    def setUp(self):
        path = TemporaryDirectory(prefix="runner_protocol_test_")
        self.addCleanup(path.cleanup)
        self.tmp = Path(path.name)

    @staticmethod
    def change(path, old, new):
        text = path.read_text()
        if text.count(old) != 1:
            raise AssertionError(f"stale test fixture in {path}: {old!r}")
        path.write_text(text.replace(old, new))


class Baseline(Scratch):
    def test_guide_indexes_every_package_once(self):
        guide = GUIDE.read_text()
        index = guide.split("\n## Package index\n", 1)[1].split("\n## ", 1)[0]
        links = re.findall(r"\]\(([^)]+/README\.md)\)", index)
        expected = [(path.parent / "README.md").resolve() for path in ROOT.glob("*/BUILD.bazel")]
        self.assertTrue(expected)
        self.assertCountEqual([(GUIDE.parent / link).resolve() for link in links], expected)

    def test_repository_metadata(self):
        definitions, _, hashes = check.inventory(ROOT, None)
        for key, digest in hashes.items():
            self.assertRegex(digest, r"\Asha256:[0-9a-f]{64}\Z", key)
        check.reviewed(ROOT, hashes)
        policies = check.check_production(ROOT, definitions)
        rows = vss.check(ROOT / "locations", None)
        vss.check_shapes(ROOT / "vss_shape", rows)
        surface.check(ROOT / "boundaries.tsv", rows, definitions, None)
        members = schema.check(ROOT / "members.tsv", None)
        routes = wire.check(ROOT / "routes", members, definitions, None)
        dto.check(ROOT / "fields", members)
        dto.check_incoming(ROOT / "incoming", members, {p for r in routes for p in (r.request, r.response)})
        vss_payload.check(ROOT, members, rows)
        adjacent.check(ROOT, members)
        member_scope.check(ROOT / "member_scope.tsv", members)
        hooks, mapped = callbacks.check(ROOT / "callbacks.tsv", definitions, None)
        properties = callbacks.property_names(ROOT / "property_items/specs/Lib.antt", None)
        probe_fields = dto.check_probe_fields(ROOT / "worker_probes/specs/Lib.antt", None)
        check.context_keys(ROOT / "capabilities", None)
        controls = check.cases(ROOT, definitions)
        rows = dict(re.findall(r"(?m)^\| \[[^\n]+?\]\(\.\./src/Runner\.Rattle/github_protocol/([^)]+)\)"
                               r" \| ([^\n]+) \|$", GUIDE.read_text()))
        links = len(check.production_calls(ROOT, definitions))
        self.assertRegex(rows["production.tsv"], rf"^{links} explicit links to {policies} production functions\b")
        self.assertRegex(rows["contracts.json"], rf"^{len(definitions)} proof libraries with "
                         rf"{sum(map(len, definitions.values()))} source-mapped functions\b")
        self.assertRegex(rows["mutations.tsv"], rf"^{len(controls)} changes\b")
        self.assertRegex(rows["callbacks.tsv"], rf"^{hooks} sites, {mapped} linked to contracts\b")
        self.assertIn(f"{properties} property types", rows["callbacks.tsv"])
        self.assertIn(f"{probe_fields} implicit connectivity fields", rows["callbacks.tsv"])

    def test_policy_link_cannot_move_into_a_comment_or_string(self):
        shutil.copy(ROOT / "production.tsv", self.tmp)
        for package in check.PRODUCTION_DEPS:
            shutil.copytree(ROOT / package, self.tmp / package)
        source = self.tmp / "queue_patch/src/lib.rt"
        for replacement in ('local(code) // wire_rules::legacy_result(code)',
                            'local("wire_rules::legacy_result(code)")'):
            with self.subTest(replacement=replacement):
                shutil.copy(ROOT / "queue_patch/src/lib.rt", source)
                self.change(source, "wire_rules::legacy_result(code)", replacement)
                rules = {k: check.functions(self.tmp / k / "src/lib.rt") for k in check.PRODUCTION_DEPS}
                with self.assertRaisesRegex(ValueError, "protocol and production"):
                    check.check_production(self.tmp, rules)

    def test_contract_lock_allows_body_changes_only(self):
        folder = self.tmp / "routes"
        shutil.copytree(ROOT / "routes", folder)
        lib = folder / "src/lib.rt"

        def digest():
            return check.library(folder, None)[2]

        expected = digest()
        self.change(lib, "(SignedBlob, Put, SignedQuery)", "(SignedBlob, Put, JobBearer)")
        # Detecting the wrong credential is a job for the theorem, as tested
        # separately by the real Bazel regression suite.
        self.assertEqual(expected, digest())
        self.change(lib, "ensures origin", "ensures different")
        self.assertNotEqual(expected, digest())
        self.change(lib, "ensures different", "ensures origin")
        self.change(folder / "proofs/Lib.antt", "pub signed-upload :", "pub renamed :")
        self.assertNotEqual(expected, digest())

    def test_generated_obligations_can_change_but_provenance_is_locked(self):
        folder = self.tmp / "bindings"
        shutil.copytree(ROOT / "bindings", folder)
        proofs = folder / "proofs/Lib.antt"
        expected = check.library(folder, None)[2]
        with proofs.open("a") as output:
            output.write("\npub new-loop {𝓁} : new-loop-goal {𝓁}\n")
            output.write("abbrev pub new {𝓁} : new-given {𝓁, _}\n")
        self.assertEqual(expected, check.library(folder, None)[2])
        self.change(proofs, "pub same-row :", "pub renamed :")
        self.assertNotEqual(expected, check.library(folder, None)[2])

    def test_proof_settings_are_mandatory(self):
        folder = self.tmp / "jobs"
        shutil.copytree(ROOT / "jobs", folder)
        self.change(folder / "BUILD.bazel", "proved = True", "proved = False")
        with self.assertRaisesRegex(ValueError, "proof settings"):
            check.library(folder, None)

    def test_unaccounted_source_and_assumptions(self):
        folder = self.tmp / "jobs"
        shutil.copytree(ROOT / "jobs", folder)
        extra = folder / "privileged.rt"
        extra.write_text("pub fn other() {}\n")
        with self.assertRaisesRegex(ValueError, "unaccounted"):
            check.library(folder, None)
        extra.unlink()
        with (folder / "specs/Lib.antt").open("a") as output:
            output.write("pub axiom assumption : Bool\n")
        with self.assertRaisesRegex(ValueError, "assumption"):
            check.library(folder, None)

    def test_disallowed_function_forms(self):
        lib = self.tmp / "lib.rt"
        valid = "#![total]\npub fn f() -> bool\n    ensures ok { result ≡ true }\n{\n    true\n}\n"
        for old, new in [("#![total]", ""), ("ensures", "requires"), ("result", "true"), ("ensures ok", "ensures"),
                         ("ensures ok", "ensures value"), ("pub fn", "fn"), ("    true\n", "    unsafe { true }\n")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                lib.write_text(valid.replace(old, new))
                check.functions(lib)

    def test_quoted_source_cannot_hide_or_supply_a_contract(self):
        path = self.tmp / "lib.rt"
        header = "#![total]\npub fn f() -> bool\n    ensures checked { result ≡ true }\n{\n"
        # The non-ASCII text also checks that the offsets used by mutations
        # are character offsets into the unchanged source.
        line = '    let _ = "https://example.invalid/λ/\\"//unsafe"; true // unsafe\n'
        text = header + line + "}\n"
        path.write_text(text)
        function = check.functions(path)["f"]
        self.assertEqual(line.strip(), text[function.start:function.end].strip())
        for altered in (text.replace("; true", "; unsafe { true }"),
                        text.replace("#![total]", 'let _ = "#![total]";'),
                        text.replace("ensures checked { result ≡ true }", '"ensures ok { result }"')):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                path.write_text(altered)
                check.functions(path)

    def test_sparse_export_rejects_missing_or_linked_files(self):
        with self.assertRaisesRegex(ValueError, "missing source directory"):
            upstream.from_directory(self.tmp)
        for project in upstream.PROJECTS:
            (self.tmp / "src" / project).mkdir(parents=True)
        (self.tmp / upstream.PROBES).mkdir(parents=True)
        original = self.tmp / "original"
        original.write_text("// fixture")
        (self.tmp / PROBE).symlink_to(original)
        with self.assertRaisesRegex(ValueError, "not a regular source file"):
            upstream.from_directory(self.tmp)
        with self.assertRaisesRegex(ValueError, "Node checks"):
            upstream.validate({})

    def test_anchor_must_resolve_to_code(self):
        source = {PROBE: ["// comment", "Call();"]}
        self.assertEqual((PROBE, 2, 2), upstream.source_range(f"{PROBE}:2-2", source))
        for suffix in (":1-1", ":2-3", ":2-1", ":0-2", ":2"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                upstream.source_range(PROBE + suffix, source)
        with self.assertRaises(ValueError):
            upstream.source_range("src/Runner.Listener/../Probe.cs:1-1", None)

    def test_boundary_coverage_disallows_overlap_or_unknown_calls(self):
        path = self.tmp / "boundaries.tsv"
        source = {PROBE: ["public Task SendAsync() {", "    await client.SendAsync(request);", "}"]}
        rules = {"client": {"send": None}}
        first = "source\tkind\trule\tpurpose\n" + f"{PROBE}:1-2\tservice\tclient.send\tSend the message.\n"
        path.write_text(first)
        self.assertEqual(1, surface.check(path, [], rules, source))
        with self.assertRaisesRegex(ValueError, "missing policy"):
            surface.check(path, [], {}, source)
        source[PROBE].append("client.GetAsync(url);")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            surface.check(path, [], rules, source)
        path.write_text(first + f"{PROBE}:2-4\tservice\tclient.send\tSend another message.\n")
        with self.assertRaisesRegex(ValueError, "exactly one"):
            surface.check(path, [], rules, source)

    def test_documentation_ranges_are_unique_and_in_bounds(self):
        folder = self.tmp / "package"
        folder.mkdir()
        readme = folder / "README.md"
        readme.write_text("Probe.cs:1-2,3 and src/Runner.Listener/Probe.cs:4")
        source = {PROBE: ["line"] * 4}
        self.assertEqual(3, check.notes(self.tmp, source))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            check.notes(self.tmp, {**source, "src/Runner.Worker/Probe.cs": ["line"] * 4})
        with self.assertRaisesRegex(ValueError, "missing source anchor"):
            check.notes(self.tmp, {PROBE: ["line"] * 3})

    def test_source_is_required_unless_explicitly_skipped(self):
        with patch.object(check, "from_history", return_value=None), patch.object(sys, "argv", ["check.py"]):
            with self.assertRaisesRegex(ValueError, "pinned source missing"):
                check.main()
        with patch.object(sys, "argv", ["check.py", "--metadata-only", "--print-lock"]):
            with self.assertRaisesRegex(ValueError, "requires the pinned upstream source"):
                check.main()

    def test_delegated_transport_census(self):
        lines = ["await git.GitFetch(context);", "await docker.DockerLogin(context);",
                 "await git.GitLFSFetch(context);", "await git.GitSubmoduleUpdate(context);",
                 'var args = "ls-remote --exit-code {uri} HEAD";', "await git.GitSubmoduleClean(context);"]
        self.assertEqual([1, 2, 3, 4, 5], [site.number for site in surface.detect({PROBE: lines})])

    def test_github_allowlist_checks_original_and_rejects_secret(self):
        folder = self.tmp / "capabilities"
        shutil.copytree(ROOT / "capabilities", folder)
        with self.assertRaisesRegex(ValueError, "differs from"):
            check.context_keys(folder, {"src/Runner.Worker/GitHubContext.cs": ["changed"]})
        self.change(folder / "specs/Lib.antt", wire.octets("action_path"), wire.octets("token"))
        with self.assertRaisesRegex(ValueError, "token"):
            check.context_keys(folder, None)

    def test_dto_and_enum_members(self):
        source = {PROBE: [
            "public class Row {",
            '    [DataMember(Name = "jobId", EmitDefaultValue = false)]',
            "    public Guid JobID { get; set; }",
            "    [DataMember(EmitDefaultValue = false)] public int? Number;",
            "    [JsonIgnore] public string Hidden;",
            "}", "public enum Outcomes {", '    [EnumMember(Value = "ok")] Good = 7,', "}",
        ]}
        rows = schema.extract(source)
        self.assertEqual([("Row", "jobId"), ("Row", "Number"), ("Row", "-"), ("Outcomes", "ok")],
                         [(m.owner, m.name) for m in rows])
        self.assertEqual(("NonDefault", "NonNull"), (dto.inclusion(rows[0]), dto.inclusion(rows[1])))
        self.assertEqual("7", rows[-1].kind)
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            dto.inclusion(replace(rows[1], kind="NewValueType"))
        table = self.tmp / "members.tsv"
        table.write_text(schema.table(rows))
        source[PROBE][2] = "    public string JobID { get; set; }"
        with self.assertRaisesRegex(ValueError, "differ"):
            schema.check(table, source)

    def test_default_annotation_order(self):
        source = {PROBE: [
            "public class Limits", "{",
            "    [DefaultValue(true)]", "    [DataMember(EmitDefaultValue = false)]",
            "    public bool Enabled { get; set; }",
            "    [DataMember(EmitDefaultValue = false)]", "    [DefaultValue(3600)]",
            "    public int Timeout { get; set; }", "}",
        ]}
        first, second = schema.extract(source)
        self.assertEqual("EmitDefaultValue=false,DefaultValue=true", first.settings)
        self.assertEqual("EmitDefaultValue=false,DefaultValue=3600", second.settings)

    def test_every_typed_direct_payload_requires_a_field_model(self):
        members = schema.check(ROOT / "members.tsv", None)
        known = {"@RunnerGroupList", "@AgentJobRequestMessage", "@AcquireJobRequest"}
        self.assertTrue(dto.check_incoming(ROOT / "incoming", members, known))
        with self.assertRaisesRegex(ValueError, "unmodeled direct wire types"):
            dto.check_incoming(ROOT / "incoming", members, known | {"@ProtocolMessage"})
        changed = [replace(m, settings="EmitDefaultValue=false") if
                   m.owner == "Step" and m.member == "Enabled" else m for m in members]
        with self.assertRaisesRegex(ValueError, "Step.Enabled"):
            dto.incoming(changed)
        fields = {f.slot: f.key for f in dto.incoming(members)}
        self.assertEqual("default", fields["GroupIsDefault"])
        self.assertEqual("displayNameToken", fields["UsesDisplayNameToken"])
        self.assertEqual("parameters", fields["CredentialsSerializedParameters"])

    def test_inline_request_checks_values_and_replacement_condition(self):
        sources = {
            "Tenant": [
                "var bodyObject = new Dictionary<string, string>()",
                '{ {"url", githubUrl}, {"runner_event", runnerEvent} };',
            ],
            "Register": [
                "var bodyObject = new Dictionary<string, Object>()",
                '{ {"url", githubUrl}, {"group_id", runnerGroupId}, {"name", agent.Name},',
                '{"version", agent.Version}, {"updates_disabled", agent.DisableUpdate},',
                '{"ephemeral", agent.Ephemeral}, {"labels", agent.Labels}, {"public_key", publicKey}, };',
                'if (replace) { bodyObject.Add("runner_id", agent.Id); bodyObject.Add("replace", replace); }',
            ],
        }
        rows = {row.operation: row for row in wire.load(ROOT / "routes/routes.tsv")}
        for op, preamble in sources.items():
            body = [*preamble, 'new StringContent(StringUtil.ConvertToJson(bodyObject), null, "application/json");']
            names = rows[op].request
            wire.check_form(op, names, body)
            with self.assertRaisesRegex(ValueError, "members"):
                wire.check_form(op, names + ",extra", body)
            for change in (("githubUrl", "githubToken"), ("application/json", "text/plain")):
                with self.subTest(op=op, change=change), self.assertRaisesRegex(ValueError, "inline"):
                    wire.check_form(op, names, [s.replace(*change) for s in body])
            if op == "Register":
                for change in (("agent.DisableUpdate", "agent.Ephemeral"), ("if (replace)", "if (!replace)"),
                               ("agent.Id", "runnerGroupId")):
                    with self.subTest(change=change), self.assertRaisesRegex(ValueError, "binding|replacement"):
                        wire.check_form(op, names, [s.replace(*change) for s in body])

    def test_route_policy_and_declared_payload_are_required(self):
        definitions = check.inventory(ROOT, None)[0]
        members = schema.check(ROOT / "members.tsv", None)
        with self.assertRaisesRegex(ValueError, "undeclared payload"):
            wire.check(ROOT / "routes", [], definitions, None)
        folder = self.tmp / "routes"
        shutil.copytree(ROOT / "routes", folder)
        self.change(folder / "routes.tsv", "acquirejob\tRunnerOAuth", "acquirejob\tJobBearer")
        with self.assertRaisesRegex(ValueError, "disagree"):
            wire.check(folder, members, definitions, None)

    def test_vss_signatures_preserve_order_spelling_and_types(self):
        rows = vss.check(ROOT / "locations", None)
        for op, change in (
            ("GetAgentRequest", {"route": "requestId,poolId"}),
            ("GetPackages", {"query": "top,includeToken"}),
            ("GetTimeline", {"query": "includeRecords,changeId"}),
            ("UpdateRecords", {"body": "List<TimelineRecord>"}),
            ("GetAgentRequest", {"response": "TaskAgent"}),
        ):
            with self.subTest(op=op, change=change):
                changed = [replace(r, **change) if r.active and r.operation == op else r for r in rows]
                with self.assertRaisesRegex(ValueError, "VSS route, query or payload|review VSS payload"):
                    vss.check_shapes(ROOT / "vss_shape", changed)

    def test_route_and_query_projections_require_the_reviewed_lookup_rules(self):
        rows = vss.check(ROOT / "locations", None)
        for field, value, reason in (
            ("route", "poolId,POOLID", "duplicate route"),
            ("route", "Area", "duplicate route"),
            ("route", "resource", "duplicate route"),
            ("route", "nonasciié", "review route"),
            ("query", "includeToken,includeToken", "duplicate query"),
            ("query", "a,b,c,d,e,f,g,h", "review query"),
        ):
            with self.subTest(field=field, value=value):
                changed = [replace(row, **{field: value}) if row.operation == "GetPackages" else row
                           for row in rows]
                with self.assertRaisesRegex(ValueError, reason):
                    vss.shapes(changed)

    def test_vss_payload_coverage_peels_nested_collections(self):
        locations = vss.check(ROOT / "locations", None)
        members = schema.check(ROOT / "members.tsv", None)
        objects = vss_payload.payloads(locations)
        self.assertEqual(20, len(objects))
        self.assertTrue({"AgentJobRequestMessage", "VssJsonCollectionWrapper", "TimelineRecord"} <= objects)
        changed = [replace(row, body="VssJsonCollectionWrapper<IEnumerable<ProtocolMessage>>")
                   if row.operation == "UpdateRecords" and row.active else row for row in locations]
        with self.assertRaisesRegex(ValueError, "unmodeled VSS object payloads.*ProtocolMessage"):
            vss_payload.check(ROOT, members, changed)

    def test_vss_declarations_keep_ignored_and_required_fields_distinct(self):
        members = schema.check(ROOT / "members.tsv", None)
        queue = {f.slot: f for f in vss_payload.select("queue_fields", members)}
        self.assertIsNone(queue["RequestLockToken"].name)
        self.assertEqual("NonNull", queue["RequestResult"].mode)
        self.assertEqual("Include", queue["RequestRequestId"].mode)
        records = vss_payload.select("timeline_fields", members)
        self.assertEqual({"containerId", "path", "itemType", "status"}, {f.name for f in records if f.required})
        self.assertEqual("type", next(f.name for f in records if f.slot == "RecordRecordType"))
        changed = [replace(m, attribute="DataMember", name="LockToken")
                   if m.owner == "TaskAgentJobRequest" and m.member == "LockToken" else m for m in members]
        with self.assertRaisesRegex(ValueError, "specifications disagree"):
            vss_payload.check(ROOT, changed, [])

    def test_projected_members_cannot_refer_to_an_excluded_model(self):
        members = schema.check(ROOT / "members.tsv", None)
        roles = member_scope.classify(members)
        signed = [m for m in members if m.owner == "SignedUrl"]
        self.assertEqual({"Url", "SignatureExpires"}, {m.member for m in signed})
        self.assertTrue(all(roles[m.source] == "timeline_fields" for m in signed))
        for value in ("Profile", "List<Profile?>", "IDictionary<string, Profile[]>"):
            changed = [replace(m, kind=value) if m.owner == "ActionsStorageArtifact" and
                       m.member == "SignedContent" else m for m in members]
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "unmodeled nested.*Profile"):
                member_scope.classify(changed)

    def test_no_implicit_exemptions_for_new_classes_or_duplicate_declarations(self):
        members = schema.check(ROOT / "members.tsv", None)
        example = next(m for m in members if m.owner == "WorkflowTemplate")
        extra = replace(example, source="src/Sdk/WorkflowParser/Extra.cs:1-2", owner="Extra")
        with self.assertRaisesRegex(ValueError, "unclassified declaration"):
            member_scope.classify([*members, extra])
        with self.assertRaisesRegex(ValueError, "duplicate serialization"):
            member_scope.classify([*members, example])
        with self.assertRaisesRegex(ValueError, "overlapping roles"):
            member_scope.assign({example.source: "parser"}, example.source, "incoming")

    def test_nested_null_defaults_and_explicit_ignores(self):
        members = schema.check(ROOT / "members.tsv", None)
        fields = {f.slot: f for f in adjacent.nested(members)}
        self.assertEqual("NonNull", fields["SettingsStoredHosted"].mode)
        self.assertEqual("NonDefault", fields["SettingsEphemeral"].mode)
        self.assertIsNone(fields["SettingsIsHostedServer"].name)
        self.assertIsNone(fields["JobJobContainerResourceAlias"].name)
        self.assertEqual("Include", fields["ExactPairValue"].mode)
        changed = [replace(m, name="hosted") if m.member == "_isHostedServer" else m for m in members]
        with self.assertRaisesRegex(ValueError, "configuration field contracts"):
            adjacent.check(ROOT, changed)

    def test_enum_ordinals_and_declared_spelling(self):
        members = schema.check(ROOT / "members.tsv", None)
        values = {e.slot: e for e in adjacent.enums(members)}
        self.assertEqual(4, values["StepTypeAction"].number)
        self.assertEqual(3, values["TimelineRecordStateDelayed"].number)
        self.assertEqual("prepare_job", values["HookCommandPrepareJob"].name)
        indices = [i for i, m in enumerate(members) if m.owner == "TimelineRecordState"]
        a, b = indices[:2]
        members[a], members[b] = members[b], members[a]
        with self.assertRaisesRegex(ValueError, "enum values"):
            adjacent.check(ROOT, members)

    def test_dap_local_ignores_and_aliases(self):
        members = schema.check(ROOT / "members.tsv", None)
        fields = {f.slot: f for f in adjacent.debugger(members)}
        self.assertEqual("request_seq", fields["ResponseRequestSeq"].name)
        self.assertEqual("adapterID", fields["InitializeRequestArgumentsAdapterId"].name)
        self.assertTrue(fields["ResponseBody"].local_ignore)
        self.assertFalse(fields["RequestArguments"].local_ignore)
        changed = [replace(m, settings="-") if (m.owner, m.member) == ("Response", "Body")
                   else m for m in members]
        with self.assertRaisesRegex(ValueError, "debugger fields"):
            adjacent.check(ROOT, changed)

    def test_vss_classification_and_version_cannot_drift(self):
        folder = self.tmp / "locations"
        shutil.copytree(ROOT / "locations", folder)
        path = folder / "locations.tsv"
        self.change(path, "sdk-only\tGetAgent\t", "runner\tGetAgent\t")
        with self.assertRaisesRegex(ValueError, "classification"):
            vss.check(folder, None)
        self.change(path, "runner\tGetAgent\t", "sdk-only\tGetAgent\t")
        first = path.read_text().splitlines()[1]
        self.change(path, first, first.replace("\t6.0.2\t", "\t6.0.1\t"))
        with self.assertRaisesRegex(ValueError, "clauses"):
            vss.check(folder, None)


class Callbacks(Scratch):
    def test_implicit_probe_result_members_and_constructor(self):
        path = ROOT / "worker_probes/specs/Lib.antt"
        properties = [f"    public {kind} {name} {{ get; set; }}" for kind, name in dto.PROBE_FIELDS]
        fixture = "\n".join(["private class CheckResult", "{",
                             "    public CheckResult() { StartTime = DateTime.UtcNow; }",
                             *properties, "}"])
        source = {dto.PROBE_SOURCE: fixture.splitlines()}
        self.assertEqual(dto.check_probe_fields(path, source), 8)
        for old, new in (("DateTime.UtcNow", "DateTime.Now"), ("EndpointIPs", "EndpointIps"),
                         ("string[]", "string"), ("public string DNSError", "[JsonIgnore] public string DNSError"),
                         ("public int DNS", "public int Extra { get; set; } public int DNS")):
            self.assertIn(old, fixture)
            with self.subTest(edit=new), self.assertRaisesRegex(ValueError, "CheckResult shape"):
                dto.check_probe_fields(path, {dto.PROBE_SOURCE: fixture.replace(old, new).splitlines()})
        with self.assertRaisesRegex(ValueError, "one CheckResult"):
            dto.check_probe_fields(path, {dto.PROBE_SOURCE: (fixture + "\n" + fixture).splitlines()})

    def test_probe_key_acronyms_indices_and_omissions(self):
        path = self.tmp / "Lib.antt"
        original = (ROOT / "worker_probes/specs/Lib.antt").read_text()

        def encoded(key):
            return "[ " + ", ".join(str(v) for v in key.encode("ascii")) + " ]"

        for old, new in (("endpointIPs", "endpointIps"), ("dnsError", "dNSError"),
                         ("dnsResolutionDurationInMs", "dnsresolutionDurationInMs")):
            path.write_text(original)
            self.change(path, encoded(old), encoded(new))
            with self.subTest(name=new), self.assertRaisesRegex(ValueError, "CheckResult names"):
                dto.check_probe_fields(path, None)
        for before, after in (("(eqb i 7)", "(eqb i 8)"), ("(eqb i 0)", "(eqb i 1)")):
            path.write_text(original.replace(before, after))
            with self.assertRaisesRegex(ValueError, "CheckResult names"):
                dto.check_probe_fields(path, None)

    def test_callback_source_and_contract_both_required(self):
        policy = self.tmp / "probe"
        policy.mkdir()
        sources = policy / "sources.tsv"
        reference = PROBE + ":1-1"
        sources.write_text(f"read\t{reference}\tRead the named property.\n")
        definitions = {"probe": {"read": object()}}
        table = self.tmp / "callbacks.tsv"
        row = f"{reference}\tJsonConverter\tRead<bool>\tcontract\tprobe.read\tDecode legacy readiness."
        table.write_text(callbacks.HEADER + "\n" + row + "\n")
        line = "[JsonConverter(typeof(Read<bool>))]"
        source = {PROBE: [line, "private bool Ready;"]}
        self.assertEqual(callbacks.check(table, definitions, source), (1, 1))
        for changed in ([line, line], [line.replace("bool", "int")], ["private bool Ready;"]):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "inventory differs"):
                callbacks.check(table, definitions, {PROBE: changed})
        with self.assertRaisesRegex(ValueError, "unknown callback policy"):
            callbacks.check(table, {}, None)
        self.change(sources, ":1-1", ":2-2")
        with self.assertRaisesRegex(ValueError, "lacks the callback anchor"):
            callbacks.check(table, definitions, source)
        table.write_text(callbacks.HEADER + "\n" + row.replace("contract", "local-parser") + "\n")
        with self.assertRaisesRegex(ValueError, "scope"):
            callbacks.check(table, definitions, None)

    def test_local_parser_cannot_supply_a_wire_converter(self):
        parser = "src/Sdk/WorkflowParser/ObjectTemplating/Tokens/TemplateToken.cs"
        table = self.tmp / "callbacks.tsv"
        row = f"{parser}:16-16\tJsonConverter\tTemplateTokenJsonConverter\tlocal-parser"
        table.write_text(callbacks.HEADER + "\n" + row + "\tpayload.template_read\tSame type name.\n")
        with self.assertRaisesRegex(ValueError, "local parser"):
            callbacks.check(table, {}, None)

    def test_callback_detection_ignores_commented_attributes_and_plain_dictionaries(self):
        lines = ["//[OnDeserialized]", "[JsonDictionary]", " [OnSerialized]",
                 "private void OnSerialized(StreamingContext context)",
                 "options.Converters.Add(new StringEnumConverter());",
                 "[JsonDictionary(ItemConverterType = typeof(MyItems))]"]
        self.assertEqual(callbacks.detect({PROBE: lines}), [
            callbacks.Site(PROBE + ":3-3", "OnSerialized", "OnSerialized"),
            callbacks.Site(PROBE + ":5-5", "Registered", "StringEnumConverter"),
            callbacks.Site(PROBE + ":6-6", "JsonDictionary", "MyItems"),
        ])
        for invalid in (["[OnSerializing]", lines[3]], ["[JsonConverter(variable)]"],
                        ["serializer.Converters.Add(converter);"]):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "unexpected"):
                callbacks.detect({PROBE: invalid})

    def test_sdk_property_limits_are_recomputed_in_contract_units(self):
        path = self.tmp / "Lib.antt"
        shutil.copy(ROOT / "property_values/specs/Lib.antt", path)
        declarations = [
            "const Int32 c_maxPropertyNameLengthInChars = 400;",
            "const Int32 c_maxStringValueLength = 4 * 1024 * 1024;",
            "const Int32 c_maxByteValueSize = 8 * 1024 * 1024;",
            "DateTime s_minAllowedDateTime = new DateTime(1753, 1, 1, 0, 0, 0, DateTimeKind.Utc);",
            "DateTime s_maxAllowedDateTime = DateTime.SpecifyKind(DateTime.MaxValue, DateTimeKind.Utc).AddDays(-1);",
            'Double s_minNegative = Double.Parse("-1.79E+308", CultureInfo.InvariantCulture);',
            'Double s_maxNegative = Double.Parse("-2.23E-308", CultureInfo.InvariantCulture);',
            'Double s_minPositive = Double.Parse("2.23E-308", CultureInfo.InvariantCulture);',
            'Double s_maxPositive = Double.Parse("1.79E+308", CultureInfo.InvariantCulture);',
        ]
        callbacks.property_limits(path, {callbacks.VALIDATION: declarations})
        for old, new, message in [
            ("4 * 1024", "3 * 1024", "spelling units"),
            ("1753", "1754", "date ticks"),
            ("AddDays(-1)", "AddDays(-2)", "date ticks"),
            ("-2.23", "-2.21", "symmetric"),
            ("1.79E", "1.78E", "real bits"),
        ]:
            wrong = [line.replace(old, new) for line in declarations]
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, message):
                callbacks.property_limits(path, {callbacks.VALIDATION: wrong})
        self.change(path, "ltb utc", "leb utc")
        with self.assertRaisesRegex(ValueError, "date ticks"):
            callbacks.property_limits(path, {callbacks.VALIDATION: declarations})

    def test_property_type_lookup_and_clr_mapping_must_agree(self):
        path = self.tmp / "Lib.antt"
        shutil.copy(ROOT / "property_items/specs/Lib.antt", path)
        kinds = ("Boolean Byte Char DateTime Decimal Double Int16 Int32 Int64 SByte Single String "
                 "UInt16 UInt32 UInt64 Byte[] Guid").split()
        fixture = ["s_validPropertyTypeStrings = new Dictionary<String, Type>(StringComparer.OrdinalIgnoreCase)",
                   "{", *[f'    {{ "System.{k}", typeof({k}) }},' for k in kinds], "};"]
        self.assertEqual(callbacks.property_names(path, {callbacks.VALIDATION: fixture}), len(kinds))
        wrong = [line.replace("typeof(String)", "typeof(Object)") for line in fixture]
        with self.assertRaisesRegex(ValueError, "allowlist differs"):
            callbacks.property_names(path, {callbacks.VALIDATION: wrong})
        self.change(path, "let n = in_lowercase s in", "let n = s in")
        with self.assertRaisesRegex(ValueError, "lookup differs"):
            callbacks.property_names(path, None)


class Rejection(unittest.TestCase):
    def test_failure_must_be_the_intended_postcondition(self):
        case = check.Mutation("fixture", "test", "true", "false")
        definition = check.Definition("", ("checked",), 0, 4)
        target = "//fixture:fixture"
        expected = ("ERROR: Checking the theorem of //fixture:fixture failed:\n"
                    "error: \x60test\x60 has goals that its tactic doesn't prove\n"
                    "    goal returns-clause-checked, line 4 : result ≡ true\n")
        negative.verify_output(expected, {target: (case, definition)})
        for wrong in ["", "ERROR: build failed", expected + expected,
                      expected.replace("returns-clause-checked", "precondition"),
                      expected.replace("checked", "unrelated"),
                      expected.replace("returns-clause-checked", "returns"),
                      expected + "    goal returns-clause-other, line 4 : result ≡ false\n",
                      expected + "    goal loop-invariant, line 6 : result ≡ false\n",
                      expected.replace("has goals", "syntax error")]:
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                negative.verify_output(wrong, {target: (case, definition)})

    def test_mutation_edits_exactly_one_function_body(self):
        case = check.Mutation("fixture", "test", "true", "false")
        prefix = "true "
        definition = check.Definition("", ("checked",), len(prefix), len(prefix) + 4)
        self.assertEqual("true false true", case.apply("true true true", definition))
        with self.assertRaisesRegex(ValueError, "stale"):
            case.apply("true false true", definition)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            case.apply("true true true", replace(definition, end=14))


if __name__ == "__main__":
    unittest.main()
