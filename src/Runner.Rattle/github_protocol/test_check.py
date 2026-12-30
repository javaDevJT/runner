#!/usr/bin/env python3
"""Fast offline controls for the protocol inventory and proof rejection checker."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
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
import context_calls
import delivery
import dto
import member_scope
import negative
import readers
import replay
import schema
import sdk_errors
import server_calls
import surface
import telemetry
import templates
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
        vss.check_responses(ROOT / "vss_reader", rows)
        classes, translations = sdk_errors.check(ROOT, None)
        surface.check(ROOT / "boundaries.tsv", rows, definitions, None)
        members = schema.check(ROOT / "members.tsv", None)
        routes = wire.check(ROOT / "routes", members, definitions, None)
        self.assertEqual(readers.check(ROOT, routes, None), 19)
        dto.check(ROOT / "fields", members)
        dto.check_incoming(ROOT / "incoming", members, {p for r in routes for p in (r.request, r.response)})
        vss_payload.check(ROOT, members, rows)
        adjacent.check(ROOT, members)
        self.assertEqual(replay.check(ROOT, members, None), (19, 33))
        member_scope.check(ROOT / "member_scope.tsv", members)
        hooks, mapped = callbacks.check(ROOT / "callbacks.tsv", definitions, None)
        created, merged = telemetry.check(ROOT / "telemetry.tsv", definitions, None)
        delivery_sites, clients = delivery.check(ROOT / "deliveries.tsv", definitions, None)
        context_sites, uses = context_calls.check(ROOT / "context_calls.tsv", definitions, None)
        methods, direct, forwards, factories = server_calls.check(ROOT / "server_calls.tsv", definitions, None)
        accesses, metrics = telemetry.check_steps(ROOT / "step_telemetry.tsv", definitions, members, None)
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
        self.assertRegex(rows["exception_keys/classes.tsv"], rf"^{classes} SDK exception classes\b")
        self.assertRegex(rows["exception_keys/mappings.tsv"], rf"^{translations} translations\b")
        self.assertRegex(rows["callbacks.tsv"], rf"^{hooks} sites, {mapped} linked to contracts\b")
        self.assertRegex(rows["telemetry.tsv"], rf"^{created} creation sites and {merged} queue merges\b")
        self.assertRegex(rows["deliveries.tsv"], rf"^{delivery_sites} sites including {clients} client calls\b")
        self.assertRegex(rows["context_calls.tsv"], rf"^{context_sites} sites including {uses} calls\b")
        self.assertRegex(rows["server_calls.tsv"],
                         rf"^{methods} methods, {direct} direct calls, {forwards} forwards and {factories} service lookups\b")
        self.assertRegex(rows["step_telemetry.tsv"], rf"^{accesses} references to {metrics} step fields\b")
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

    def test_named_raw_body_link_cannot_move_to_another_function(self):
        # Config refresh independently links the same selector. Counting
        # distinct production functions alone would miss a moved call here.
        package = "raw_entity"
        with patch.object(check, "PRODUCTION_DEPS", {package: check.PRODUCTION_DEPS[package]}):
            folder = self.tmp / package / "src"
            folder.mkdir(parents=True)
            source = folder / "lib.rt"
            shutil.copy(ROOT / package / "src/lib.rt", source)
            rules = {package: check.functions(source)}
            calls = check.production_calls(self.tmp, rules)
            self.assertIn(("raw_entity.readable", "wire_rules::refresh_body"), calls)
            (self.tmp / "production.tsv").write_text(check.production_table(calls))
            check.check_production(self.tmp, rules)
            self.change(source, "pub fn readable(", "pub fn unrelated(")
            moved = {package: check.functions(source)}
            self.assertEqual({target for _, target in calls},
                             {target for _, target in check.production_calls(self.tmp, moved)})
            with self.assertRaisesRegex(ValueError, "protocol and production"):
                check.check_production(self.tmp, moved)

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

    def test_proof_helpers_freeze_equations_and_example_values(self):
        # Changing what a proposition measures can silently weaken a proof
        # even if the theorem and all public function signatures stay put.
        for name, old, new in (
            ("uses_split", "success (Some _) = true", "success (Some _) = false"),
            ("action_build", "Returned (pos 2)", "Returned (pos 3)"),
        ):
            with self.subTest(library=name):
                folder = self.tmp / name
                shutil.copytree(ROOT / name, folder)
                expected = check.library(folder, None)[2]
                self.change(folder / "proofs/Lib.antt", old, new)
                self.assertNotEqual(expected, check.library(folder, None)[2])

    def test_controlled_helper_boundaries(self):
        folder = self.tmp / "example"
        (folder / "proofs").mkdir(parents=True)
        file = folder / "proofs/Lib.antt"
        file.write_text(
            "abbrev choice : Bool → Bool\n"
            "choice true = true\n\n"
            "choice false = false\n"
            "pub example : choice true ≡ true\n"
            "example = refl\n"
            "abbrev pub equal :\n    choice false ≡ false\nequal = refl\n"
        )
        baseline = check.statements(folder)
        self.change(file, "example = refl", "example = grind")
        self.change(file, "equal = refl", "equal = grind")
        self.assertEqual(baseline, check.statements(folder))
        self.change(file, "choice false = false", "choice false = true")
        self.assertNotEqual(baseline, check.statements(folder))
        file.write_text("abbrev choice : Bool\npub sample : choice ≡ true\nsample = refl\n")
        with self.assertRaisesRegex(ValueError, "missing proof helper equations"):
            check.statements(folder)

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

    def test_each_clause_must_observe_an_output(self):
        path = self.tmp / "lib.rt"
        valid = ("#![total]\npub fn keep(a: &mut [u8], b: &[u8]) -> bool\n"
                 "    ensures success { result ≡ true }\n"
                 "    ensures preserved { a.new ≡ a.old }\n{\n    true\n}\n")
        path.write_text(valid)
        self.assertEqual(("success", "preserved"), check.functions(path)["keep"].clauses)
        for term in ["a.old", "b.new", "b.result", "a.old // result", '"result"', "shared.new"]:
            with self.subTest(term=term), self.assertRaisesRegex(ValueError, r"keep\.preserved .*output"):
                path.write_text(valid.replace("a.new", term))
                check.functions(path)

    def test_earlier_clause_cannot_borrow_a_later_result(self):
        path = self.tmp / "lib.rt"
        path.write_text("#![total]\npub fn keep(a: bool) -> bool\n"
                        "    ensures identity { a ≡ a }\n"
                        "    ensures success { result ≡ a }\n{\n    a\n}\n")
        with self.assertRaisesRegex(ValueError, r"keep\.identity .*output"):
            check.functions(path)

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

    def test_schema_set_includes_only_the_three_embedded_inputs(self):
        self.assertEqual(set(upstream.SCHEMAS), {
            "src/Runner.Worker/action_yaml.json",
            "src/Sdk/DTPipelines/workflow-v1.0.json",
            "src/Sdk/WorkflowParser/workflow-v1.0.json",
        })
        for project in upstream.PROJECTS:
            (self.tmp / "src" / project).mkdir(parents=True)
        (self.tmp / upstream.PROBES).mkdir(parents=True)
        fixture = b'{"text":"client.SendAsync()"}\n'
        for name in upstream.SCHEMAS:
            path = self.tmp / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(fixture)
        files = upstream.from_directory(self.tmp)
        self.assertEqual(set(files), set(upstream.SCHEMAS))
        locks = {name: "sha256:" + sha256(fixture).hexdigest() for name in files}
        with (patch.dict(upstream.HELPERS, {}, clear=True), patch.dict(upstream.SCHEMAS, locks),
              patch.object(upstream, "FILE_COUNT", 0), patch.object(upstream, "DIGEST", sha256().hexdigest())):
            source = upstream.validate(files)
            self.assertEqual(surface.detect(source), [])
            notes = self.tmp / "spec" / "README.md"
            notes.parent.mkdir()
            notes.write_text("action_yaml.json:1 and DTPipelines/workflow-v1.0.json:1")
            self.assertEqual(check.notes(self.tmp, source), 2)
            notes.write_text("workflow-v1.0.json:1")
            with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
                check.notes(self.tmp, source)
            for name in files:
                with self.subTest(name=name):
                    self.assertEqual(upstream.source_range(f"{name}:1-1", source), (name, 1, 1))
                    with self.assertRaisesRegex(ValueError, "embedded action and workflow schemas"):
                        upstream.validate({**files, name: b'{}'})
                    with self.assertRaisesRegex(ValueError, "embedded action and workflow schemas"):
                        upstream.validate({k: v for k, v in files.items() if k != name})
            with self.assertRaisesRegex(ValueError, "invalid source anchor"):
                upstream.source_range("src/Runner.Worker/other.json:1-1", None)

    def test_anchor_must_resolve_to_code(self):
        source = {PROBE: ["// comment", "Call();"]}
        self.assertEqual((PROBE, 2, 2), upstream.source_range(f"{PROBE}:2-2", source))
        for suffix in (":1-1", ":2-3", ":2-1", ":0-2", ":2"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                upstream.source_range(PROBE + suffix, source)
        with self.assertRaises(ValueError):
            upstream.source_range("src/Runner.Listener/../Probe.cs:1-1", None)

    def test_cancel_range_must_include_the_flush_after_the_grace_wait(self):
        lines = []
        spans = {}
        for method in ("InitializeCoordinator", "DescribeSteps", "ReportCompletedSteps",
                       "StartBackgroundStep", "ExecuteBackgroundStepCoreAsync",
                       "WaitForUnwaitedStepsAsync", "RunControlFlowAsync", "WaitForStepTasksAsync",
                       "CancelStepsAsync", "CancelWithGracePeriodAsync", "CompleteWaitedSteps"):
            first = len(lines) + 1
            lines.extend([f"    private async Task {method}()", "    {"])
            if method == "CancelStepsAsync":
                lines.extend(["        if (active.Length > 0)", "        {",
                              "            await CancelWithGracePeriodAsync(active);",
                              "        }", "        CompleteWaitedSteps(cancelStepIds);"])
            lines.append("    }")
            spans[method] = (first, len(lines))
        def references(library):
            return {name: set(spans.values()) for name in check.functions(ROOT / library / "src/lib.rt")}

        refs = references("background_run")
        check.coordinator_anchors(lines, refs, "background_run")
        first, last = spans["CancelStepsAsync"]
        refs["lookup"].remove((first, last))
        refs["lookup"].add((first, last - 2))
        with self.assertRaisesRegex(ValueError, "lookup must cover all of CancelStepsAsync"):
            check.coordinator_anchors(lines, refs, "background_run")
        output = references("background_messages")
        check.coordinator_anchors(lines, output, "background_messages")
        output["detail"].remove(spans["ReportCompletedSteps"])
        with self.assertRaisesRegex(ValueError, "detail must cover all of ReportCompletedSteps"):
            check.coordinator_anchors(lines, output, "background_messages")
        with self.assertRaisesRegex(ValueError, "review coordinator method inventory"):
            check.coordinator_anchors(lines + ["    private void Added()", "    {", "    }"],
                                      refs, "background_run")

    def test_boundary_coverage_disallows_overlap_or_unknown_calls(self):
        path = self.tmp / "boundaries.tsv"
        table = self.tmp / "client/sources.tsv"
        table.parent.mkdir()
        table.write_text(f"send\t{PROBE}:2-2\tSend the message.\n")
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

    def test_boundary_needs_the_named_policy_on_every_call_line(self):
        path = self.tmp / "boundaries.tsv"
        path.write_text("source\tkind\trule\tpurpose\n" +
                        f"{PROBE}:1-4\tservice\tclient.send\tSend both messages.\n")
        source = {PROBE: ["public Task SendAsync() {", "  client.SendAsync(first);",
                          "  client.SendAsync(second);", "}"]}
        rules = {"client": {"send": None, "other": None}}
        table = self.tmp / "client/sources.tsv"
        table.parent.mkdir()
        # The package covers both calls, but the chosen function misses the second.
        table.write_text(f"send\t{PROBE}:1-2\tSend the first message.\n"
                         f"other\t{PROBE}:3-4\tSend the next message.\n")
        self.assertEqual(0, surface.check(path, [], rules, None))
        with self.assertRaisesRegex(ValueError, r"Probe\.cs:3:.*client\.send"):
            surface.check(path, [], rules, source)
        table.write_text(f"send\t{PROBE}:2-2,{PROBE}:3-3\tSend both messages.\n")
        self.assertEqual(2, surface.check(path, [], rules, source))

    def test_boundary_anchor_must_cover_the_same_file_and_interval(self):
        path = self.tmp / "boundaries.tsv"
        path.write_text("source\tkind\trule\tpurpose\n" +
                        f"{PROBE}:2-2\tservice\tclient.send\tSend the message.\n")
        other = "src/Runner.Worker/Probe.cs"
        source = {PROBE: ["Connect();", "client.SendAsync(first);"], other: ["Connect();", "Skip();"]}
        rules = {"client": {"send": None}}
        table = self.tmp / "client/sources.tsv"
        table.parent.mkdir()
        for ref in (f"{other}:2-2", f"{PROBE}:1-1"):
            table.write_text(f"send\t{ref}\tSend the message.\n")
            for snapshot in (None, source):
                with self.subTest(ref=ref, metadata=snapshot is None):
                    with self.assertRaisesRegex(ValueError, "no overlapping source anchor for client.send"):
                        surface.check(path, [], rules, snapshot)

    def test_sdk_only_boundary_excludes_the_call_from_proof_claims(self):
        path = self.tmp / "boundaries.tsv"
        first = "source\tkind\trule\tpurpose\n" + f"{PROBE}:1-1\tsdk-only\t-\tUnused SDK overload.\n"
        source = {PROBE: ["client.SendAsync(first);"]}
        path.write_text(first)
        self.assertEqual(1, surface.check(path, [], {}, source))
        path.write_text(first.replace("\t-\t", "\tclient.send\t"))
        with self.assertRaisesRegex(ValueError, "inactive SDK code cannot claim a proof"):
            surface.check(path, [], {"client": {"send": None}}, source)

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

    def test_dispatch_binds_verb_and_call_to_the_named_policy(self):
        rows = {row.operation: row for row in wire.load(ROOT / "routes/routes.tsv")}
        row = replace(rows["Tar"], source=f"{PROBE}:1-3", policy="client.lookup")
        source = {PROBE: ["client.PostAsync(request);", "client.GetAsync(url);", "Finish();"]}
        for library in ("client", "direct_request"):
            (self.tmp / library).mkdir()
        lookup = self.tmp / "client/sources.tsv"
        lookup.write_text(f"lookup\t{PROBE}:1-3\tSelect a lookup.\n")
        target = self.tmp / "direct_request/sources.tsv"
        target.write_text(f"target\t{PROBE}:2-2\tIssue the GET.\n")
        wire.dispatch(self.tmp, [row], None)
        wire.dispatch(self.tmp, [row], source)
        with self.assertRaisesRegex(ValueError, "unanchored dispatch"):
            wire.dispatch(self.tmp, [replace(row, method="Post")], source)
        with self.assertRaisesRegex(ValueError, "has no anchor"):
            wire.dispatch(self.tmp, [replace(row, policy="client.unrelated")], None)
        target.write_text(f"target\t{PROBE}:1-1,{PROBE}:2-2\tBoth calls.\n")
        with self.assertRaisesRegex(ValueError, "stale direct dispatch"):
            wire.dispatch(self.tmp, [row], source)
        target.write_text(f"target\t{PROBE}:1-3\tBroad region only.\n")
        with self.assertRaisesRegex(ValueError, "missing direct request anchor"):
            wire.dispatch(self.tmp, [row], None)

    def test_generic_send_requires_the_method_in_the_sending_client(self):
        rows = {row.operation: row for row in wire.load(ROOT / "routes/routes.tsv")}
        row = rows["Complete"]
        other = "src/Runner.Common/Other.cs"
        source = {PROBE: ['var verb = new HttpMethod("POST");', "await Send2Async(verb);"],
                  other: ['new HttpMethod("POST");']}
        spans = [(PROBE, 1, 2), (other, 1, 1)]
        self.assertEqual({(PROBE, 2)}, wire.send_lines(row, spans, source, surface.detect(source)))
        source[PROBE][0] = 'var verb = new HttpMethod("GET");'
        with self.assertRaisesRegex(ValueError, "missing Post"):
            wire.send_lines(row, spans, source, surface.detect(source))
        source[PROBE] = ['var verb = new HttpMethod("POST");', "await SendAsync<Result>(verb);"]
        with self.assertRaisesRegex(ValueError, "expected dispatch"):
            wire.send_lines(row, spans, source, surface.detect(source))

    def test_dispatch_keeps_both_storage_paths_and_the_final_seal(self):
        row = next(row for row in wire.load(ROOT / "routes/routes.tsv") if row.operation == "Append")
        source = {PROBE: ["client.AppendBlockAsync(stream);", "client.SealAsync();",
                          "new HttpRequestMessage(HttpMethod.Put, uri);", "client.SendAsync(request);"]}
        ranges = [(PROBE, 1, 4)]
        self.assertEqual({(PROBE, n) for n in (1, 2, 4)},
                         wire.send_lines(row, ranges, source, surface.detect(source)))
        for number in (1, 2, 4):
            before = source[PROBE][number - 1]
            source[PROBE][number - 1] = "Skip();"
            with self.subTest(removed=number), self.assertRaisesRegex(ValueError, "expected dispatch"):
                wire.send_lines(row, ranges, source, surface.detect(source))
            source[PROBE][number - 1] = before

    def test_node_dispatch_distinguishes_tunnel_from_inner_get(self):
        rows = {row.operation: row for row in wire.load(ROOT / "routes/routes.tsv")}
        source = {path: ["method: 'GET',", "https.request(options);", "method: 'CONNECT',",
                         "http.request(proxy);", "https.get(target);"] for path in upstream.HELPERS}
        ranges = [(path, 1, 5) for path in source]
        sites = surface.detect(source)
        self.assertEqual({(p, 4) for p in source}, wire.send_lines(rows["NodeTunnel"], ranges, source, sites))
        self.assertEqual({(p, n) for p in source for n in (2, 5)},
                         wire.send_lines(rows["NodeHttps"], ranges, source, sites))
        with self.assertRaisesRegex(ValueError, "both Node helpers"):
            wire.send_lines(rows["NodeTunnel"], ranges[:1], source, sites)
        source[next(iter(source))][4] = "http.request(inner);"
        with self.assertRaisesRegex(ValueError, "expected dispatch"):
            wire.send_lines(rows["NodeHttps"], ranges, source, surface.detect(source))

    def test_shared_registration_switch_cannot_supply_the_callers_verb(self):
        rows = {row.operation: row for row in wire.load(ROOT / "routes/routes.tsv")}
        path = "src/Runner.Common/RunnerDotcomServer.cs"
        lines = [
            'return await RetryRequest<DistributedTask.WebApi.Runner>(githubApiUrl, githubToken, RequestType.Post, 3, "message", body);',
            "switch (requestType)",
            "{",
            "case RequestType.Post:",
            "    response = await httpClient.PostAsync(githubApiUrl, body);",
            "    break;",
            "case RequestType.Delete:",
            "    response = await httpClient.DeleteAsync(githubApiUrl);",
            "    break;",
            "}",
        ]
        spans = [(path, 1, len(lines))]

        def resolve(fixture):
            source = {path: fixture}
            return wire.send_lines(rows["Register"], spans, source, surface.detect(source))

        self.assertEqual({(path, 5)}, resolve(lines))
        for old, new in [("Post", "Delete"), ("3,", "5,"), ("WebApi.Runner", "WebApi.Other")]:
            changed = [lines[0].replace(old, new), *lines[1:]]
            with self.subTest(old=old), self.assertRaisesRegex(ValueError, "RetryRequest caller"):
                resolve(changed)
        with self.assertRaisesRegex(ValueError, "RetryRequest branch"):
            resolve([*lines[:3], lines[6], *lines[4:6], lines[3], *lines[7:]])
        with self.assertRaisesRegex(ValueError, "RetryRequest branch"):
            resolve([*lines[:4], lines[4].replace(", body", ", null"), *lines[5:]])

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

    def test_response_types_follow_the_sdk_return_signature(self):
        rows = vss.check(ROOT / "locations", None)
        index = next(i for i, r in enumerate(rows) if r.operation == "RefreshRunnerConfig")
        directory = ROOT / "vss_reader"
        self.assertEqual(rows[index].response, "string")
        changed = rows.copy()
        changed[index] = replace(changed[index], response="TaskAgent")
        with self.assertRaisesRegex(ValueError, "response theorem"):
            vss.check_responses(directory, changed)
        shutil.copytree(directory, self.tmp / "reader")
        self.change(self.tmp / "reader/proofs/Lib.antt", "(reader RefreshRunnerConfig ≡ Envelope)",
                    "(reader RefreshRunnerConfig ≡ Typed)")
        with self.assertRaisesRegex(ValueError, "response theorem"):
            vss.check_responses(self.tmp / "reader", rows)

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


class FunctionControls(Scratch):
    def setUp(self):
        super().setUp()
        self.control_file = self.tmp / "mutations.tsv"
        self.first = "fixture\tgrant\ttrue\tfalse\n"
        self.second = "fixture\trenew\tfalse\ttrue\n"
        source = self.tmp / "fixture/src/lib.rt"
        source.parent.mkdir(parents=True)
        source.write_text("true\nfalse\n")
        self.definitions = {"fixture": {
            "grant": check.Definition(") -> bool", ("start",), 0, 4),
            "renew": check.Definition(") -> bool", ("continue",), 5, 10),
        }}

    def test_control_for_each_function(self):
        self.control_file.write_text(self.first + self.second)
        tests = check.cases(self.tmp, self.definitions)
        self.assertEqual([case.function for case in tests], ["grant", "renew"])

    def test_multiple_controls_for_one_function_cannot_cover_its_neighbor(self):
        self.control_file.write_text(self.first + "fixture\tgrant\ttrue\t!true\n")
        with self.assertRaisesRegex(ValueError, r"missing negative controls for fixture\.renew"):
            check.cases(self.tmp, self.definitions)

    def test_same_name_in_another_library_does_not_cover_renew(self):
        other = self.tmp / "other/src/lib.rt"
        other.parent.mkdir(parents=True)
        other.write_text("true\nfalse\n")
        self.definitions["other"] = self.definitions["fixture"]
        self.control_file.write_text(self.first + self.second + "other\tgrant\ttrue\tfalse\n")
        with self.assertRaisesRegex(ValueError, r"missing negative controls for other\.renew"):
            check.cases(self.tmp, self.definitions)

    def test_duplicate_control_rejected_even_with_all_functions_present(self):
        self.control_file.write_text(self.first + self.second + self.second)
        with self.assertRaisesRegex(ValueError, "each protocol library"):
            check.cases(self.tmp, self.definitions)

    def test_empty_library_still_requires_a_control(self):
        self.definitions["empty"] = {}
        self.control_file.write_text(self.first + self.second)
        with self.assertRaisesRegex(ValueError, "each protocol library"):
            check.cases(self.tmp, self.definitions)


class ProductionCoverage(Scratch):
    def setUp(self):
        super().setUp()
        self.build = self.tmp / "BUILD.bazel"
        # The production inventory validates the Release and control builds
        # before it follows the fixture's policy dependencies.
        self.build.write_text(
            'config_setting(name="release", values={"compilation_mode": "opt"})\n'
            'config_setting(name="optimizer_control", values={"compilation_mode": "opt"},\n'
            '               define_values={"runner_optimizer": "control"})\n'
            'rattle_binary(name="runner", proved=True, deps=["//decision", "@rattle//library/std"],\n'
            '              fallback=False, o3=select({":optimizer_control": False, ":release": True,\n'
            '                                         "//conditions:default": False}))\n'
        )
        self.policy = self.tmp / "decision/src/lib.rt"
        self.policy.parent.mkdir(parents=True)
        self.policy.write_text(
            '#![total]\n// pub fn ignored() -> bool\n'
            'pub fn send() -> bool\n    ensures yes { result ≡ true }\n{\n    true\n}\n'
        )
        self.protocol = self.tmp / "github_protocol"
        self.model = self.protocol / "testcase/src/lib.rt"
        self.model.parent.mkdir(parents=True)
        self.model.write_text(
            '#![total]\npub fn submit() -> bool\n    ensures accepted { result ≡ true }\n'
            '{\n    decision::send()\n}\n'
        )
        self.rules = {"testcase": check.functions(self.model)}
        (self.protocol / "production.tsv").write_text(
            check.production_table([("testcase.submit", "decision::send")])
        )

    def verify(self, strict=True):
        with patch.object(check, "PRODUCTION_DEPS", {"testcase": ["//decision"]}):
            return check.check_production(self.protocol, self.rules, require_coverage=strict)

    def test_linked_policy_ignores_temporary_bazel_targets(self):
        temporary = self.tmp / "protocol_regression_0/src/lib.rt"
        temporary.parent.mkdir(parents=True)
        temporary.write_text("pub fn experiment() {}\n")
        self.assertEqual(self.verify(), 1)

    def test_unchanged_table_cannot_hide_a_new_unlinked_function(self):
        self.policy.write_text(self.policy.read_text() +
                               'pub fn stop() -> bool\n    ensures no { result ≡ false }\n{\n    false\n}\n')
        self.assertEqual(self.verify(strict=False), 1)
        with self.assertRaisesRegex(ValueError, "Unlinked .*decision::stop"):
            self.verify()

    def test_renamed_function_rejects_the_stale_target(self):
        self.change(self.policy, "fn send", "fn dispatch")
        with self.assertRaisesRegex(ValueError, "undeclared .*decision::send"):
            self.verify()

    def test_ignore_neither_a_new_library_nor_an_extra_source(self):
        self.change(self.build, '"//decision"', '"//decision", "//additional"')
        other = self.tmp / "additional/src/lib.rt"
        other.parent.mkdir(parents=True)
        shutil.copy(self.policy, other)
        with self.assertRaisesRegex(ValueError, "Unlinked .*additional::send"):
            self.verify()
        (other.parent / "another.rt").write_text("")
        with self.assertRaisesRegex(ValueError, "one production policy source"):
            self.verify()

    def test_unsupported_source_layout_fails_closed(self):
        self.change(self.policy, "pub fn send", "pub  fn send")
        with self.assertRaisesRegex(ValueError, "review production function declarations"):
            self.verify()


class WorkerTemplates(Scratch):
    def test_find_methods_and_resolve_each_call_once(self):
        lines = [
            "        public Job.Foo Load(IContext context);",
            "        public Job.Foo Load(IContext context)",
            "        {",
            '            var token = TemplateReader.Read(context, "action-root", reader, fileId, out _);',
            "        }",
        ]
        body = templates.methods(lines)["Load"]
        self.assertEqual(templates.entry({}, body, True), "action-root")
        with self.assertRaisesRegex(ValueError, "overload"):
            templates.methods(lines + lines)
        with self.assertRaisesRegex(ValueError, "one template root"):
            templates.entry({}, body + body, True)
        source = {templates.CONSTANTS["TemplateConstants"]: ['internal const String Step = "step-env";']}
        call = "TemplateEvaluator.Evaluate(context, TemplateConstants.Step, token, 0, null);"
        self.assertEqual(templates.entry(source, call, False), "step-env")
        with self.assertRaisesRegex(ValueError, "unknown template root"):
            templates.entry(source, call.replace(".Step", ".Other"), False)

    def test_closure_includes_recursive_types_and_excludes_server_only_types(self):
        # Two mutually recursive definitions exercise the visited set.
        source = {path: ['{"definitions": {}}'] for path in templates.SCHEMAS.values()}
        source[templates.SCHEMAS["Act"]] = ['{"definitions": {'
            '"root": {"one-of": ["map", "entries"]},'
            '"map": {"mapping": {"properties": {"x": {"type": "leaf", "required": true}},'
            '"loose-key-type": "key", "loose-value-type": "root"}},'
            '"key": {"string": {"require-non-empty": true}},'
            '"leaf": {"boolean": {}}, "entries": {"sequence": {"item-type": "root"}},'
            '"unused": {"one-of": ["elsewhere"]}}}']
        endpoints = [templates.Root("Load", "ActRoot", "ActRoot", "Load", True)]
        with patch.object(templates, "builtins", return_value={}):
            nodes = templates.reachable(source, endpoints)
            self.assertEqual(set(nodes), {"ActRoot", "ActMap", "ActKey", "ActLeaf", "ActEntries"})
            self.assertTrue(nodes["ActKey"].nonempty)
            self.assertEqual(nodes["ActMap"].fields, (("x", "ActLeaf", True),))
            self.assertEqual(nodes["ActMap"].loose, ("ActKey", "ActRoot"))
            self.assertEqual(nodes["ActEntries"].item, "ActRoot")
            missing = [replace(endpoints[0], shadow="ActUnused")]
            with self.assertRaisesRegex(ValueError, "missing template definition ActElsewhere"):
                templates.reachable(source, missing)

    def test_do_not_ignore_unmodeled_constraints(self):
        for obj in [
            {"mapping": {"loose-key-type": "string"}}, {"mapping": {"inherits": "other"}},
            {"mapping": {"properties": {"id": {"type": "string", "required": 1}}}},
            {"string": {"constant": "literal"}}, {"number": {}, "boolean": {}},
            {"sequence": {"item-type": "string", "minimum": 1}}, {"one-of": []},
        ]:
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                templates.project("Pipeline", "field", obj)
        with self.assertRaisesRegex(ValueError, "duplicate template schema member"):
            templates.unique([("field", "first"), ("field", "second")])

    def test_contexts_retain_bounds_and_distinguish_names_from_functions(self):
        def context(*names):
            return templates.project("Workflow", "values", {"string": {}, "context": names})

        self.assertEqual(templates.dependencies({"a": context("hashFiles(1,255)", "job")}),
                         {"NeedHashFiles": "hashFiles(1,255)", "NeedJob": "job"})
        for changed in ("hashFiles", "hashFiles(0,255)", "hashFiles()"):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "review context"):
                templates.dependencies({"a": context("hashFiles(1,255)"), "b": context(changed)})

    def test_drift_in_a_covered_equation_or_default_is_rejected(self):
        path = self.tmp / "Lib.antt"
        expected = {"item": {"CoreSequence": "Some CoreAny", "_": "None"}}
        correct = "item CoreSequence = Some CoreAny\nitem _ = None\n"
        path.write_text(correct)
        templates.equations(path, expected)
        for changed in (correct.replace("CoreAny", "CoreString"), correct.replace("item _ = None\n", ""),
                        correct + "item Extra = Some CoreAny\n", "\n".join(reversed(correct.splitlines()))):
            path.write_text(changed)
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "check item"):
                templates.equations(path, expected)


class ReplayedObjects(Scratch):
    def test_output_key_failure_precedes_value_filtering(self):
        schema = {"definitions": {
            "job-outputs": {"context": ["matrix"], "mapping": {
                "loose-key-type": "non-empty-string", "loose-value-type": "string-runner-context"}},
            "non-empty-string": {"string": {"require-non-empty": True}},
            "string-runner-context": {"string": {}},
        }}
        replay.output_schema(schema)
        schema["definitions"]["non-empty-string"]["string"]["require-non-empty"] = False
        with self.assertRaisesRegex(ValueError, "key constraints"):
            replay.output_schema(schema)
        schema["definitions"]["job-outputs"]["mapping"]["loose-key-type"] = "string"
        with self.assertRaisesRegex(ValueError, "output map"):
            replay.output_schema(schema)

    def test_fields_and_agent_aliases_cover_the_declarations(self):
        members = schema.check(ROOT / "members.tsv", None)
        for owner, member in [("TaskAgentReference", "OSDescription"), ("TaskAgent", "m_properties"),
                              ("TimelineRecord", "TimelineId"), ("TimelineRecord", "m_variables")]:
            with self.subTest(member=member), self.assertRaisesRegex(ValueError, "coverage changed"):
                replay.check(ROOT, [m for m in members if (m.owner, m.member) != (owner, member)], None)

    def test_model_cannot_cross_wire_replayed_fields(self):
        for package in ("record_modes", "agent_body", "crash_patch"):
            dest = self.tmp / package / "specs"
            dest.mkdir(parents=True)
            shutil.copy(ROOT / package / "specs/Lib.antt", dest)
        members = schema.check(ROOT / "members.tsv", None)
        self.assertEqual(replay.check(self.tmp, members, None), (19, 33))
        self.change(self.tmp / "record_modes/specs/Lib.antt", "field Name = RecordName", "field Name = RecordId")
        with self.assertRaisesRegex(ValueError, "timeline field coverage"):
            replay.check(self.tmp, members, None)

    def test_known_agent_assignment_forms(self):
        lines = ["    private TaskAgent UpdateExistingAgent(TaskAgent agent)", "    {",
                 "        agent.Version = BuildConstants.RunnerPackage.Version;", "        agent.Labels.Clear();",
                 "        if (labels)", "        {", "            agent.Labels.Add(label);", "        }",
                 "    }", "    agent.Id = 8;"]
        body = replay.method(lines, "private TaskAgent UpdateExistingAgent(")
        self.assertEqual(replay.agent_writes(body), {"Version": "CurrentVersion", "Labels": "Rebuilt"})
        with self.assertRaisesRegex(ValueError, "unrecognized replacement"):
            replay.agent_writes(body + ["agent.Id = 8;"])
        with self.assertRaisesRegex(ValueError, "duplicate replacement"):
            replay.agent_writes(body + ["agent.Version = ephemeral;"])
        with self.assertRaisesRegex(ValueError, "expected exactly one"):
            replay.method(lines + lines, "private TaskAgent UpdateExistingAgent(")

    def test_record_clone_and_direct_edits(self):
        self.assertEqual(replay.clone_members(["this.Log = new TaskLogReference",
                                               "this.Id = recordToBeCloned.Id;"]), {"Log", "Id"})
        with self.assertRaisesRegex(ValueError, "clone cross-wired"):
            replay.clone_members(["this.WorkerName = recordToBeCloned.Name;"])
        self.assertEqual(replay.crash_edits(["jobRecord.Issues.Add(issue);"]), {"Issues": "Append"})
        with self.assertRaisesRegex(ValueError, "unrecognized worker crash"):
            replay.crash_edits(["jobRecord.Issues.Clear();"])
        with self.assertRaisesRegex(ValueError, "repeated worker crash"):
            replay.crash_edits(["jobRecord.ErrorCount++;"] * 2)

    def test_guarded_merge_and_collection_updates(self):
        body = ["dict.Add(rec.Id, rec);", "timelineRecord.Name = rec.Name ?? timelineRecord.Name;",
                "if (rec.ErrorCount > 0)", "{", "timelineRecord.ErrorCount = rec.ErrorCount;", "}",
                "if (rec.Issues.Count > 0)", "{", "timelineRecord.Issues.Clear();",
                "timelineRecord.Issues.AddRange(rec.Issues.Select(i => i.Clone()));", "}",
                "foreach (var variable in rec.Variables)", "{",
                "timelineRecord.Variables[variable.Key] = variable.Value.Clone();", "}"]
        expected = {"Name": "Defined", "Issues": "Nonempty", "Variables": "Overlay",
                    "ErrorCount": "Positive", "Order": "First"}
        self.assertEqual(replay.merge_rules(body, set(expected)), expected)
        for index, bad in [(0, "dict.Add(rec.ParentId, rec);"), (1, "timelineRecord.Name = rec.RefName;"),
                           (2, "if (rec.ErrorCount >= 0)"), (6, "if (rec.Issues.Count >= 0)"),
                           (8, "continue;"), (11, "foreach (var variable in rec.Other)")]:
            wrong = body.copy()
            wrong[index] = bad
            with self.subTest(change=bad), self.assertRaises(ValueError):
                replay.merge_rules(wrong, set(expected))

    def test_unmodeled_extension_data_fails_before_member_replay(self):
        members = schema.check(ROOT / "members.tsv", None)
        for value in ("[JsonExtensionData]", "[JsonExtensionDataAttribute]", "class X : IExtensibleDataObject"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "extension data"):
                replay.check(ROOT, members, {PROBE: [value]})


class RawReaders(Scratch):
    def setUp(self):
        super().setUp()
        self.routes = wire.load(ROOT / "routes/routes.tsv")
        self.rows = {row.operation: row for row in self.routes}

    def test_result_overload_and_error_body(self):
        code = ('var r = await SendAsync<object>(new HttpMethod("POST"), '
                'requestUri: uri, readErrorBody: true, cancellationToken: stop);')
        self.assertEqual(readers.result_client(self.rows["Ack"], code), "profile Ack = Some (Ignore true)")
        for original, changed, diagnostic in (
            ("SendAsync<object>", "Send2Async", "helper or type"),
            ("<object>", "<TaskAgentMessage>", "helper or type"),
            ('"POST"', '"DELETE"', "raw method"),
            ("readErrorBody: true", "readErrorBody: false", "error read"),
            ("readErrorBody: true, ", "", "error read"),
        ):
            with self.subTest(change=changed), self.assertRaisesRegex(ValueError, diagnostic):
                readers.result_client(self.rows["Ack"], code.replace(original, changed))

    def test_two_result_helpers_in_one_region_fail(self):
        code = 'await Send2Async(new HttpMethod("POST"), uri);'
        self.assertEqual(readers.result_client(self.rows["Complete"], code), "profile CompleteJob = Some Complete")
        with self.assertRaisesRegex(ValueError, "one raw result"):
            readers.result_client(self.rows["Complete"], code + code)

    def test_results_method_arguments_and_put(self):
        row = self.rows["LogUrl"]
        code = "await GetResultsSignedURLResponse<GetSignedJobLogsURLRequest, GetSignedJobLogsURLResponse>(uri);"
        self.assertEqual(readers.direct_client(row, code), "reader LogUrl _ _ = Grant JobLog")
        with self.assertRaisesRegex(ValueError, "Results helper"):
            readers.direct_client(row, code.replace("JobLogsURLResponse", "StepLogsURLResponse"))
        put = "await SendAsync(request, HttpCompletionOption.ResponseHeadersRead); if (!response.IsSuccessStatusCode)"
        self.assertEqual(readers.direct_client(self.rows["Append"], put), "reader Append _ _ = Upload")
        with self.assertRaisesRegex(ValueError, "storage reply"):
            readers.direct_client(self.rows["Append"], put.replace("ResponseHeadersRead", "ResponseContentRead"))

    def test_launch_both_versions_and_error_type(self):
        code = ("await GetLaunchSignedURLResponse<ActionReferenceRequestList>(uri); "
                "await ReadJsonContentAsync<ActionDownloadInfoResponseCollection>(response); ") * 2
        with self.assertRaisesRegex(ValueError, "success and error types"):
            readers.direct_client(self.rows["Resolve"], code)
        full = code + "await ReadJsonContentAsync<ActionDownloadResolutionErrorCollection>(response);"
        self.assertEqual(readers.direct_client(self.rows["Resolve"], full),
                         "reader Resolve s helpful = Launch (reply helpful s)")
        with self.assertRaisesRegex(ValueError, "both Launch"):
            readers.direct_client(self.rows["Resolve"], full.replace("ActionReferenceRequestList", "T", 1))

    def test_launch_version_status_and_exception_selection(self):
        server = """if (!displayHelpfulActionsDownloadErrors)
            return _launchClient.GetResolveActionsDownloadInfoAsync(...);
            return _launchClient.GetResolveActionsDownloadInfoAsyncV2(...);"""
        client = """GetResolveActionsDownloadInfoAsync()
            await ReadJsonContentAsync<ActionDownloadInfoResponseCollection>
            GetResolveActionsDownloadInfoAsyncV2()
            if (response.IsSuccessStatusCode)
                await ReadJsonContentAsync<ActionDownloadInfoResponseCollection>
            if (response.StatusCode == HttpStatusCode.UnprocessableEntity)
                await ReadJsonContentAsync<ActionDownloadResolutionErrorCollection>
                if (errors?.Errors != null && errors.Errors.Any())
                throw new UnresolvableActionDownloadInfoException();
            else if (response.StatusCode == HttpStatusCode.TooManyRequests)
                throw new NonRetryableActionDownloadInfoException();
            else throw new Exception();"""
        readers.launch_order(server, client)
        with self.assertRaisesRegex(ValueError, "Launch version"):
            readers.launch_order(server.replace("!", ""), client)
        for before, after in (
            ("response.IsSuccessStatusCode", "!response.IsSuccessStatusCode"),
            ("UnprocessableEntity", "BadRequest"),
            ("TooManyRequests", "ServiceUnavailable"),
            ("NonRetryableActionDownloadInfoException", "Exception"),
        ):
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, "Launch status"):
                readers.launch_order(server, client.replace(before, after))

    def test_extra_subclass_fails_even_before_checking_routes(self):
        source = {path: [f"class {Path(path).stem} : RawHttpClientBase"] for path in set(readers.CLIENT.values())}
        source[PROBE] = ["class NewClient : RawHttpClientBase"]
        with self.assertRaisesRegex(ValueError, "client set"):
            readers.clients(source)

    def test_dispatch_and_catch_all_match_the_table(self):
        for package in ("raw_reader", "direct_reader"):
            shutil.copytree(ROOT / package / "specs", self.tmp / package / "specs")
        self.assertEqual(readers.check(self.tmp, self.routes, None), 19)
        for package, original, changed in (
            ("direct_reader", "reader LogUrl _ _ = Grant JobLog", "reader LogUrl _ _ = Grant StepLog"),
            ("raw_reader", "profile Ack = Some (Ignore true)", "profile Ack = Some (Ignore false)"),
            ("raw_reader", "profile _ = None", "profile _ = Some Run"),
        ):
            path = self.tmp / package / "specs/Lib.antt"
            self.change(path, original, changed)
            with self.subTest(selector=original), self.assertRaisesRegex(ValueError, "response dispatch"):
                readers.check(self.tmp, self.routes, None)
            self.change(path, changed, original)


class ExceptionMaps(Scratch):
    def setUp(self):
        super().setUp()
        self.classes = ROOT / "exception_keys/classes.tsv"
        self.mappings = ROOT / "exception_keys/mappings.tsv"
        self.owners = [sdk_errors.Owner(*line.split("\t")) for line in self.classes.read_text().splitlines()[1:]]
        self.rows = [sdk_errors.Mapping(*line.split("\t")) for line in self.mappings.read_text().splitlines()[1:]]

    def test_class_identity_depends_on_namespace_and_parent(self):
        self.assertNotEqual(sdk_errors.locate("SecurityException", "GitHub.Services.Security",
                                              {r.name for r in self.owners}),
                            sdk_errors.locate("SecurityException", "GitHub.DistributedTask.WebApi",
                                              {r.name for r in self.owners}))
        target = sdk_errors.WEB + "RunnerNotFoundException"
        index = next(i for i, r in enumerate(self.owners) if r.name == target)
        self.assertEqual(self.owners[index].vss, "no")
        self.owners[index] = replace(self.owners[index], parent=sdk_errors.VSS)
        with self.assertRaisesRegex(ValueError, "wrong VSS ancestry"):
            sdk_errors.verify(self.owners, self.rows, None)
        with self.assertRaisesRegex(ValueError, "invalid exception inheritance"):
            sdk_errors.derived(target, {target: target})

    def test_exception_alias_ties_are_preserved(self):
        name = sdk_errors.DT + "TaskDefinitionExistsException"
        rows = [(i, r) for i, r in enumerate(self.rows) if r.alias.startswith(name + ",")]
        self.assertEqual([r.owner for _, r in rows],
                         [name, sdk_errors.DT + "TaskDefinitionExistsWithHigherVersionException"])
        index, second = rows[1]
        self.rows[index] = replace(second, alias=second.alias.replace(name, second.owner, 1))
        with self.assertRaisesRegex(ValueError, "equal-version exception aliases"):
            sdk_errors.verify(self.owners, self.rows, None)

    def test_shared_key_is_a_different_class_from_access_denied(self):
        index = next(i for i, r in enumerate(self.rows) if r.dictionary == "Base")
        original = self.rows[index]
        self.assertEqual((original.key, original.owner),
                         ("VssAccessCheckException", "GitHub.Services.Security.AccessCheckException"))
        self.rows[index] = replace(original, owner=sdk_errors.DT + "AccessDeniedException")
        with self.assertRaisesRegex(ValueError, "unexpected client key"):
            sdk_errors.verify(self.owners, self.rows, None)

    def test_sdk_contract_preserves_exact_client_keys_and_wrapping(self):
        for name in ("exception_keys", "exception_policy", "exception_unwrap"):
            shutil.copytree(ROOT / name, self.tmp / name)
        self.assertEqual(sdk_errors.check(self.tmp, None), (223, 147))
        for package, old, new in [
                ("exception_keys", sdk_errors.octets("InvalidAccessPointException"),
                 sdk_errors.octets("invalidAccessPointException")),
                ("exception_policy", "eqb kind 6 || eqb kind 8", "eqb kind 6 || eqb kind 7 || eqb kind 8"),
                ("exception_unwrap", "eqb kind 1) (Some Text)", "eqb kind 1) (Some Pair)"),
                ("exception_unwrap", sdk_errors.octets("Token"), sdk_errors.octets("token"))]:
            spec = self.tmp / package / "specs/Lib.antt"
            self.change(spec, old, new)
            with self.assertRaisesRegex(ValueError, "exception contract differs"):
                sdk_errors.check(self.tmp, None)
            shutil.copy(ROOT / package / "specs/Lib.antt", spec)

    def test_constructor_priority_and_custom_members(self):
        index = next(i for i, r in enumerate(self.owners) if r.name == sdk_errors.CHECK)
        access = self.owners[index]
        self.owners[index] = replace(access, properties=access.properties.replace("Token", "token"))
        with self.assertRaisesRegex(ValueError, "unreviewed exception members"):
            sdk_errors.verify(self.owners, self.rows, None)
        self.owners[index] = replace(access, constructors=access.constructors.replace(
            "public(String)", "protected(WrappedException)"))
        with self.assertRaisesRegex(ValueError, "review SDK reflection signatures"):
            sdk_errors.reflection(self.owners)

    def test_unrecognized_exception_syntax_is_rejected(self):
        path = sdk_errors.HTTP + "Other.cs"
        for line, message in [
                ("    [ExceptionMapping(alias)]", "expected one mapping"),
                ("    private class BadException : Exception", "unparsed exception"),
                ('    s_translatedExceptions.Add("New", typeof(New));', "unknown translation")]:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, message):
                sdk_errors.index({path: ["namespace GitHub.Other", line]})
        with self.assertRaisesRegex(ValueError, "unparsed ExampleException constructor"):
            sdk_errors.constructors("ExampleException", "    public ExampleException()")

    def test_only_the_wrapper_itself_is_exempt_from_the_class_index(self):
        example = ["namespace GitHub.Other", "    public class WrappedException : ISecuredObject",
                   '    [ExceptionMapping("0.0", "3.0", "K", "Old")]',
                   "    public class ExampleException : Exception", "    {",
                   "        public ExampleException(String message) { }", "    }"]
        classes, mappings = sdk_errors.index({sdk_errors.WRAPPED: example})
        self.assertEqual([(r.name, r.vss, r.constructors) for r in classes],
                         [("GitHub.Other.ExampleException", "no", "public(String)")])
        self.assertEqual([(r.key, r.alias, r.owner) for r in mappings],
                         [("K", "Old", "GitHub.Other.ExampleException")])
        example[1] = "    private class UnexpectedException : Exception"
        with self.assertRaisesRegex(ValueError, "unparsed exception"):
            sdk_errors.index({sdk_errors.WRAPPED: example})


class ServerCalls(Scratch):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "server_calls.tsv"
        self.server = "src/Runner.Common/RunnerServer.cs"
        self.caller = "src/Runner.Listener/Configure.cs"
        self.lines = [
            "[ServiceLocator(Default = typeof(RunnerServer))]",
            "public interface IRunnerServer : IRunnerService",
            "{",
            "    Task GetAgentsAsync(string name);",
            "    Task GetAgentsAsync(int pool, String name = null);",
            "    Task UnusedAsync();",
            "}",
            "public sealed class RunnerServer : RunnerService, IRunnerServer",
            "{",
            "    public Task GetAgentsAsync(string alias)",
            "    {",
            "        return GetAgentsAsync(0, alias);",
            "    }",
            "    public Task GetAgentsAsync(int pool, string name) => Go();",
            "    public Task UnusedAsync() => Go();",
            "}",
        ]
        self.client = [
            "var runnerServer = hostContext.GetService<IRunnerServer>();",
            "await runnerServer",
            "    .GetAgentsAsync(settings.AgentName);",
        ]
        self.source = {self.server: self.lines, self.caller: self.client}
        self.known = {"route": {"plan": None, "other": None}}
        directory = self.tmp / "route"
        directory.mkdir()
        (directory / "sources.tsv").write_text(
            f"plan\t{self.server}:10-15,{self.caller}:1-3\tForward a lookup through the service.\n"
            f"other\t{self.server}:14-15\tA different implementation anchor.\n"
        )
        rows = [
            (self.server, 10, "GetAgentsAsync/1", "direct", self.server + ":4-4"),
            (self.server, 12, "GetAgentsAsync/2", "forward", "this"),
            (self.server, 14, "GetAgentsAsync/2", "internal", self.server + ":5-5"),
            (self.server, 15, "UnusedAsync", "unused", self.server + ":6-6"),
            (self.caller, 1, "GetService", "factory", "hostContext"),
            (self.caller, 3, "GetAgentsAsync/1", "call", "runnerServer"),
        ]
        self.table = server_calls.HEADER + "\n" + "".join(
            f"{path}:{i}-{i}\tIRunnerServer\t{name}\t{role}\t{origin}\troute.plan\tCheck this server operation.\n"
            for path, i, name, role, origin in rows)
        self.path.write_text(self.table)

    def test_overload_selection_and_unused_method(self):
        for tree in (self.source, None):
            self.assertEqual(server_calls.check(self.path, self.known, tree), (3, 1, 1, 1))

    def test_inherited_disposal_and_generic_calls(self):
        service = [
            "[ServiceLocator(Default = typeof(JobServer))]",
            "public interface IJobServer : IRunnerService, IAsyncDisposable",
            "{ Task RaisePlanEventAsync<T>(T arg) where T : JobEvent; }",
            "public sealed class JobServer : RunnerService, IJobServer",
            "{",
            "    public async Task RaisePlanEventAsync<T>(T data) where T : JobEvent { }",
            "    public async ValueTask DisposeAsync() { }",
            "}",
        ]
        args = ("message.Plan.ScopeIdentifier, message.Plan.PlanType, message.Plan.PlanId, "
                "jobCompletedEvent, ")
        body = [
            "var jobCompletedEvent = new JobCompletedEvent(id);",
            f"await jobServer.RaisePlanEventAsync({args}default(CancellationToken));",
            f"await _jobServer.RaisePlanEventAsync<JobCompletedEvent>({args}CancellationToken.None);",
            "await _jobServer?.DisposeAsync();",
            "await _taskClient.RaisePlanEventAsync(evt);",
        ]
        sites = server_calls.detect({"src/Runner.Common/JobServer.cs": service, self.caller: body})
        self.assertEqual([s.member for s in sites if s.role == "call"],
                         ["RaisePlanEventAsync<T>", "RaisePlanEventAsync<T>", "DisposeAsync"])
        self.assertEqual([s.origin.split(":")[-1] for s in sites if s.role == "direct"], ["3-3", "2-2"])
        for before, after in (("<JobCompletedEvent>", "<JobAssignedEvent>"),
                              ("new JobCompletedEvent", "new JobAssignedEvent"),
                              ("Plan.PlanId", "Plan.ScopeIdentifier"),
                              ("jobCompletedEvent,", "anotherEvent,")):
            changed = [line.replace(before, after) for line in body]
            with self.subTest(after=after), self.assertRaisesRegex(ValueError, "unreviewed plan event"):
                server_calls.detect({"src/Runner.Common/JobServer.cs": service, self.caller: changed})

    def test_unreviewed_calls_and_receivers(self):
        for expression in ("other.GetAgentsAsync(settings.AgentName);", "IRunnerServer other;",
                           "var callable = runnerServer.GetAgentsAsync;", "runnerServer.NewMethod();",
                           "runnerServer.GetAgentsAsync(1, name);", "Elsewhere.GetService<IRunnerServer>();"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                server_calls.detect({**self.source, self.caller: self.client + [expression]})

    def test_wrong_locator_signature_or_forward(self):
        for before, after in [
            ("typeof(RunnerServer)", "typeof(OtherServer)"),
            ("(string alias)", "(ulong alias)"),
            ("public Task UnusedAsync()", "public Task RemovedAsync()"),
            ("GetAgentsAsync(0, alias)", "GetAgentsAsync(1, alias)"),
            ("Task UnusedAsync();", "int Item { get; }"),
        ]:
            body = [line.replace(before, after) for line in self.lines]
            with self.subTest(before=before), self.assertRaises(ValueError):
                server_calls.detect({**self.source, self.server: body})

    def test_pin_changes_force_review(self):
        for worker in (["var runnerServer = cached;", *self.client[1:]],
                       self.client + ["await runnerServer.UnusedAsync();"],
                       [l.replace("GetService", "CreateService") for l in self.client]):
            with self.subTest(worker=worker), self.assertRaisesRegex(ValueError, "server inventory differs"):
                server_calls.check(self.path, self.known, {**self.source, self.caller: worker})

    def test_must_have_exact_anchor(self):
        for policy in ("route.other", "route.unknown"):
            self.path.write_text(self.table.replace("route.plan", policy, 1))
            with self.subTest(policy=policy), self.assertRaisesRegex(
                    ValueError, "lacks the server method anchor|unknown server method policy"):
                server_calls.check(self.path, self.known, None)

    def test_metadata_requires_matching_calls_and_declarations(self):
        for before, after in [
            ("\tunused\t", "\tdirect\t"),
            ("\tcall\trunnerServer", "\tcall\tjobServer"),
            ("\tforward\tthis", "\tforward\trunnerServer"),
            ("\tGetService\tfactory", "\tGetService\tcall"),
            ("GetAgentsAsync/2\tforward", "AnotherAsync\tforward"),
        ]:
            self.path.write_text(self.table.replace(before, after))
            with self.subTest(before=before), self.assertRaises(ValueError):
                server_calls.check(self.path, self.known, None)

    def test_duplicate_and_missing_calls(self):
        rows = self.table.splitlines()
        for contents in (rows + rows[-1:], rows[:-1], rows + rows[1:2]):
            self.path.write_text("\n".join(contents) + "\n")
            with self.assertRaises(ValueError):
                server_calls.check(self.path, self.known, None)


class ContextCalls(Scratch):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "context_calls.tsv"
        self.cs = "src/Runner.Worker/ExecutionContext.cs"
        self.known = {"access": {"read": None, "save": None}}
        self.module = self.tmp / "access"
        self.module.mkdir()
        self.lines = [
            "string GetGitHubContext(string key);",
            "public string GetGitHubContext(string key)",
            'var name = Mask($"Job: {ctx.GetGitHubContext("job") ?? "workflow job"}");',
            "public void SetOutput(",
            "    string name, string value)",
            "ctx.SetOutput(",
            "    pair.Key, pair.Value);",
            "ctx.WriteWebhookPayload();",
        ]
        self.source = {self.cs: self.lines}
        self.table = context_calls.HEADER + "\n" + "\n".join([
            f"{self.cs}:1-1\tGetGitHubContext\tinterface\t-\taccess.read\tRead contract in the interface.",
            f"{self.cs}:2-2\tGetGitHubContext\tdefinition\t-\taccess.read\tImplement the getter.",
            f'{self.cs}:3-3\tGetGitHubContext\tcall\t"job"\taccess.read\tRead the job label.',
            f"{self.cs}:4-5\tSetOutput\tdefinition\t-\taccess.save\tImplement the output setter.",
            f"{self.cs}:6-7\tSetOutput\tcall\tpair.Key\taccess.save\tPublish the step output.",
            f"{self.cs}:8-8\tWriteWebhookPayload\tcall\t-\taccess.save\tStore the event.",
        ]) + "\n"
        self.path.write_text(self.table)
        (self.module / "sources.tsv").write_text(
            f"read\t{self.cs}:1-3\tRead a key from the context.\n"
            f"save\t{self.cs}:4-8\tPersist the selected output.\n"
        )

    def test_interpolated_and_split_calls(self):
        for tree in (self.source, None):
            self.assertEqual(context_calls.check(self.path, self.known, tree), (6, 3))

    def test_call_must_have_covering_proof(self):
        for policy in ("access.read", "access.unknown"):
            self.path.write_text(self.table.replace("pair.Key\taccess.save", "pair.Key\t" + policy))
            with self.assertRaisesRegex(ValueError, r"lacks the context method anchor|unknown context method policy"):
                context_calls.check(self.path, self.known, None)

    def test_inventory_tracks_role_and_operand(self):
        for key, replacement in [('"job"', '"actor"'), ("pair.Key", "other.Key"),
                                 ("interface", "definition")]:
            self.path.write_text(self.table.replace(key, replacement))
            with self.assertRaisesRegex(ValueError, "context inventory differs"):
                context_calls.check(self.path, self.known, self.source)

    def test_omission_duplicate_new_getter(self):
        records = self.table.splitlines(True)
        for data, suffix in [
            (records[:-1], []),
            (records + records[-1:], []),
            (records, ['c.GetRunnerContext("temp");']),
        ]:
            self.path.write_text("".join(data))
            with self.assertRaisesRegex(ValueError, "duplicate context method|context inventory differs"):
                context_calls.check(self.path, self.known, {self.cs: self.lines + suffix})

    def test_review_needed_on_new_shape(self):
        for line in [
            "NewGetter.GetJobContext(name);",
            "var other = context.GetCurrentExecutionContext();",
            "callback = ctx.GetGitHubContext;",
            "ctx.WriteWebhookPayload(arguments);",
            'ctx.GetRunnerContext("to" + "ol");',
            "ctx.GetGitHubContext(dynamicKey);",
            "ctx.SetOutput(Lookup(name), value);",
        ]:
            with self.subTest(line=line), self.assertRaises(ValueError):
                context_calls.detect({self.cs: [line]})

    def test_reject_unreviewable_rows_in_metadata_mode(self):
        for old, new in [
            ("pair.Key", "(dynamic)"), ("call\t-", "call\tdynamic"),
            ('"job"', "dynamic"), ("interface", "other"), ("SetOutput", "Other"),
        ]:
            self.path.write_text(self.table.replace(old, new))
            with self.subTest(old=old), self.assertRaises(ValueError):
                context_calls.check(self.path, self.known, None)


class Delivery(Scratch):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "deliveries.tsv"
        self.module = self.tmp / "deliver"
        self.module.mkdir()
        self.known = {"deliver": {"send": None, "file": None}}
        self.lines = [
            "private async Task UploadSummaryFile(ResultsUploadFileInfo file)",
            "{",
            "    await _resultsServer.",
            "        CreateResultsStepSummaryAsync(file.Path);",
            '    Trace.Info("QueueAttachFile(type, name, file)");',
            "    // _jobServer.CreateAttachmentAsync(file);",
            "    /* QueueTimelineRecordUpdate(id, row);",
            "       _fileUploadQueue.TryDequeue(out _); */",
            "    await UploadResultsFile(file, summaryHandler);",
            "}",
        ]
        self.source = {delivery.QUEUE: self.lines}
        queue = delivery.QUEUE
        self.path.write_text(delivery.HEADER + "\n" + "\n".join([
            f"{queue}:1-1\tresults\timplementation\tUploadSummaryFile\tdeliver.file\tChoose the summary path.",
            f"{queue}:3-4\tresults\tclient\t_resultsServer.CreateResultsStepSummaryAsync\tdeliver.send\tSend a summary.",
            f"{queue}:9-9\tresults\tcall\tUploadResultsFile\tdeliver.file\tCheck client readiness."]) + "\n")
        (self.module / "sources.tsv").write_text(
            f"send\t{queue}:3-4\tSummary request.\n"
            f"file\t{queue}:1-2,{queue}:9-10\tDelegate registration.\n")

    def test_ship_and_call_modes(self):
        for tree in (self.source, None):
            self.assertEqual(delivery.check(self.path, self.known, tree), (3, 1))
        sites = delivery.worker_sites(delivery.QUEUE, [
            "_task = ProcessWebConsoleLinesQueueAsync();",
            "await ProcessWebConsoleLinesQueueAsync(runOnce: true);",
            "_timelineUpdateQueue[id].Enqueue(row.Clone());",
            "recordQueue.TryDequeue(out var row);",
        ])
        self.assertEqual([(s.role, s.lane) for s in sites],
                         [("invoke", "console"), ("drain", "console"), ("put", "timeline"), ("take", "timeline")])

    def test_rejects_missing_and_extra_calls(self):
        for operation in ["_jobServer.CreateAttachmentAsync(file);", "QueueFileUpload(id, name);",
                          "_resultsServer.CreateResultsJobLogAsync(file);"]:
            with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "inventory differs"):
                delivery.check(self.path, self.known, {delivery.QUEUE: self.lines + [operation]})
        self.path.write_text("\n".join(self.path.read_text().splitlines()[:-1]) + "\n")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            delivery.check(self.path, self.known, self.source)

    def test_rejects_new_channel_and_unknown_operation(self):
        for line in ["_jobServerQueue.FlushAsync();", "_resultsServer.NewOperationAsync(file);",
                     "ProcessOtherQueueAsync();", "_fileUploadQueue.Peek();", "other.QueueNewFile(file);",
                     "await ProcessResultsUploadQueueAsync(enabled);"]:
            with self.subTest(line=line), self.assertRaises(ValueError):
                delivery.detect({delivery.QUEUE: [line]})

    def test_queue_method_group_requires_review(self):
        for line in ["Action<int> send = context.Progress;", "Attach(other.QueueAttachFile);",
                     "var saved = UpdateDetailTimelineRecord;", "var work = MergeTimelineRecords;",
                     "new Handler(_resultsServer.CreateResultsStepLogAsync);",
                     "var next = ProcessWebConsoleLinesQueueAsync;",
                     "other.Event += JobServerQueueThrottling_EventReceived;"]:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "review queue method reference"):
                delivery.detect({delivery.QUEUE: [line]})
        self.assertEqual(delivery.detect({PROBE: ['// ctx.Progress', 'Trace.Info("context.QueueAttachFile");']}), [])
        roles = [s.role for s in delivery.detect({PROBE: [delivery.SUBSCRIPTION]})]
        self.assertEqual(roles, ["subscribe"])

    def test_rejects_new_optional_caller(self):
        for method in ("Progress", "UpdateDetailTimelineRecord"):
            self.assertEqual([s.role for s in delivery.detect({PROBE: [
                f"void {method}(int value);", f"public void {method}(int value) {{}}"]})],
                ["interface", "implementation"])
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "review worker use"):
                delivery.detect({PROBE: ["context.", f"    {method}", "        (value);"]})

    def test_rejects_partial_anchor_or_reassignment(self):
        ref = delivery.QUEUE
        self.change(self.module / "sources.tsv", f"{ref}:3-4", f"{ref}:3-3")
        with self.assertRaisesRegex(ValueError, "lacks the queue anchor"):
            delivery.check(self.path, self.known, None)
        self.change(self.path, "deliver.send", "deliver.file")
        with self.assertRaisesRegex(ValueError, "lacks the queue anchor"):
            delivery.check(self.path, self.known, self.source)

    def test_rejects_wrong_lane_and_duplicate(self):
        original = self.path.read_text()
        self.path.write_text(original + original.splitlines()[-1] + "\n")
        with self.assertRaisesRegex(ValueError, "duplicate queue"):
            delivery.check(self.path, self.known, None)
        self.path.write_text(original.replace("results\tclient", "actions\tclient"))
        with self.assertRaisesRegex(ValueError, "wrong queue lane"):
            delivery.check(self.path, self.known, None)

    def test_rejects_different_client_dispatch(self):
        self.lines[3] = "    CreateResultsDiagnosticLogsAsync(file.Path);"
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            delivery.check(self.path, self.known, self.source)


class Telemetry(Scratch):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "telemetry.tsv"
        self.package = self.tmp / "reports"
        self.package.mkdir()
        self.known = {"reports": {"message": None, "merge": None}}
        self.lines = [
            "var telemetry = new JobTelemetry { Type = JobTelemetryType.General, Message = detail };",
            "context.Global.JobTelemetry.Add(telemetry);",
            "context.Global.JobTelemetry.AddRange(jobQueueTelemetry);",
            "context.Global.JobTelemetry?.Add(new JobTelemetry()",
            "{ Message = reason, Type = JobTelemetryType.ActionCommand });",
        ]
        self.path.write_text(telemetry.HEADER + "\n" + "\n".join([
            f"{PROBE}:1-2\tworker\tGeneral\treports.message\tAppend a local value.",
            f"{PROBE}:3-3\tmerge\tQueue\treports.merge\tAppend a drained list.",
            f"{PROBE}:4-5\tworker\tActionCommand\treports.message\tAppend an inline value."]) + "\n")
        (self.package / "sources.tsv").write_text(
            f"message\t{PROBE}:1-2,{PROBE}:4-5\tDirect and named values.\n"
            f"merge\t{PROBE}:3-3\tQueue contribution.\n")

    def test_parser_links_both_initializer_forms_and_a_merge(self):
        self.assertEqual(telemetry.check(self.path, self.known, {PROBE: self.lines}), (2, 1))
        self.assertEqual(telemetry.check(self.path, self.known, None), (2, 1))

    def test_unmapped_creator_and_type_drift(self):
        for index, old, new in ((0, "General", "ActionCommand"), (1, "Add(telemetry)", "Clear()"),
                                (1, "(telemetry)", "(other)"), (2, "jobQueueTelemetry", "anotherList"),
                                (3, "JobTelemetry?", "_jobTelemetries"), (4, "Message =", "Detail =")):
            with self.subTest(edit=new), self.assertRaises(ValueError):
                changed = list(self.lines)
                changed[index] = changed[index].replace(old, new)
                telemetry.check(self.path, self.known, {PROBE: changed})
        with self.assertRaisesRegex(ValueError, "unmatched telemetry construction"):
            telemetry.detect({PROBE: self.lines + [self.lines[0]]})
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            telemetry.check(self.path, self.known, {PROBE: self.lines + self.lines[-2:]})

    def test_catalog_requires_full_source_range_and_unique_policy_binding(self):
        original = self.path.read_text()
        for old, new in (("1-2", "1-3"), ("reports.merge", "reports.unknown"),
                         ("worker\tGeneral", "merge\tGeneral"), ("4-5", "1-2")):
            self.path.write_text(original.replace(old, new))
            with self.subTest(edit=new), self.assertRaises(ValueError):
                telemetry.check(self.path, self.known, None)


class StepTelemetry(Scratch):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "step_telemetry.tsv"
        self.known = {"metrics": {"capture": None}}
        self.lines = [
            "this.StepTelemetry = new ActionsStepTelemetry",
            "{", "IsEmbedded = embedded", "};",
            'child.StepTelemetry.Type = "run";',
            "context.StepTelemetry.Action = shell;",
            "context.StepTelemetry.Ref = revision;",
            "this.ErrorMessages = new List<string>();",
            "StepTelemetry.ErrorMessages.Add(message);",
            "ActionName = StepTelemetry?.Action,",
            "Ref = StepTelemetry?.Ref,",
            "Type = StepTelemetry?.Type,",
            "Global.StepsTelemetry.Add(StepTelemetry);",
        ]
        self.members = [schema.Member(PROBE, "ActionsStepTelemetry", "DataMember", name, "", "", "", "")
                        for name in ("IsEmbedded", "Type", "Action", "Ref", "ErrorMessages")]
        sites = [
            ("1-4", "set", "IsEmbedded"), ("5-5", "set", "Type"), ("6-6", "set", "Action"),
            ("7-7", "set", "Ref"), ("8-8", "initialize", "ErrorMessages"),
            ("9-9", "append", "ErrorMessages"), ("10-10", "copy", "Action"),
            ("11-11", "copy", "Ref"), ("12-12", "copy", "Type"), ("13-13", "append", "StepsTelemetry"),
        ]
        self.path.write_text(telemetry.STEP_HEADER + "\n" + "".join(
            f"{PROBE}:{span}\t{op}\t{name}\tmetrics.capture\tTrace this access.\n"
            for span, op, name in sites))
        table = self.tmp / "metrics" / "sources.tsv"
        table.parent.mkdir()
        table.write_text(f"capture\t{PROBE}:1-13\tCapture all step telemetry accesses.\n")

    def test_inventory_includes_initialized_fields_and_nullable_copies(self):
        for source in ({PROBE: self.lines}, None):
            self.assertEqual(telemetry.check_steps(self.path, self.known, self.members, source), (10, 5))

    def test_new_access_initializer_and_copy_drift(self):
        for i, new in ((2, "IsEmbedded = false"), (4, 'child.StepTelemetry.Action = "run";'),
                       (8, "StepTelemetry.ErrorMessages.Clear();"), (9, "ActionName = StepTelemetry?.Ref,"),
                       (11, "Type = StepTelemetry?.Type ?? fallback,"), (12, "Global.StepsTelemetry.Clear();"),
                       (12, "Global.StepsTelemetry.Add(other);")):
            with self.subTest(change=new), self.assertRaises(ValueError):
                changed = list(self.lines)
                changed[i] = new
                telemetry.check_steps(self.path, self.known, self.members, {PROBE: changed})
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            telemetry.check_steps(self.path, self.known, self.members, {PROBE: self.lines + self.lines[4:5]})

    def test_missing_field_copy_and_anchor(self):
        with self.assertRaisesRegex(ValueError, "unmatched step fields"):
            telemetry.check_steps(self.path, self.known, self.members[:-1], None)
        self.change(self.path, "copy\tRef", "copy\tAction")
        with self.assertRaisesRegex(ValueError, "step result copies"):
            telemetry.check_steps(self.path, self.known, self.members, None)
        self.change(self.path, "13-13", "13-14")
        with self.assertRaisesRegex(ValueError, "lacks the telemetry anchor"):
            telemetry.check_steps(self.path, self.known, self.members, None)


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
