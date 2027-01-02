"""Regression tests for the evidence checks themselves."""

from pathlib import Path
import gzip
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch

from native_coverage import check_native_coverage
from native_signatures import checks as native_signature_checks
from proof_inventory import (
    ROOT, REQUIRED, Mutation, check_library, check_runtime, inventory, postconditions, production_code,
    reviewed_imports,
)
from proof_negative import check_diagnostic, exercise, mutation_root
from proof_sources import (
    EXPRESSIONS, STEP_EXECUTORS, check_annotation_projection, check_command_table, check_coverage, check_exception_names, check_expression_functions,
    check_expression_lexer,
    check_feed_method, check_github_context, check_input_paths, check_job_context, check_job_mounts, check_legacy_result, check_lease_order, check_output_schema, check_raw_reader, check_results, check_results_delivery,
    HOOK_ORDER, check_action_identity, check_action_schema, check_environment_comparers, check_hook_order, check_runner_startup,
    check_tags, completion_catches,
)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for path in ["BUILD.bazel", "foreign-contracts.txt", "tests/linux_test.c"]:
            destination = self.root / path
            destination.parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / path, destination)
        for directory in ["src", "proofs", *REQUIRED]:
            shutil.copytree(ROOT / directory, self.root / directory)

    def replace(self, path, old, new):
        target = self.root / path
        text = target.read_text()
        self.assertIn(old, text)
        target.write_text(text.replace(old, new, 1))

    def test_intact(self):
        cases = inventory(self.root)
        self.assertGreaterEqual(len(cases), sum(len(v.split()) for v in REQUIRED.values()))
        check_coverage(cases)

    def test_release_must_use_all_passes_without_fallback(self):
        build = self.root / "BUILD.bazel"
        original = build.read_text()
        for old, new in (('":release": True', '":release": False'),
                         ('":optimizer_control": False', '":optimizer_control": True'),
                         ('"compilation_mode": "opt"', '"compilation_mode": "dbg"'),
                         ('fallback = False', 'fallback = True')):
            with self.subTest(setting=old):
                build.write_text(original)
                self.replace("BUILD.bazel", old, new)
                with self.assertRaisesRegex(ValueError, "optimizer|optimization"):
                    inventory(self.root)

    def test_benchmark_cannot_be_promoted_to_a_shipping_target(self):
        self.replace("BUILD.bazel", "testonly = True", "testonly = False")
        with self.assertRaisesRegex(ValueError, "test-only benchmark"):
            inventory(self.root)

    def test_benchmark_join_is_unique_to_the_runner(self):
        source = (self.root / "BUILD.bazel").read_text()
        join = "rattle_join(" + source.split("rattle_join(", 1)[1].split("\n)", 1)[0] + "\n)\n"
        for folder in ("", "stream_rules"):
            path = self.root / folder / "BUILD.bazel"
            original = path.read_text()
            with self.subTest(folder=folder):
                path.write_text(original + "\n" + join)
                with self.assertRaisesRegex(ValueError, "test-only benchmark"):
                    inventory(self.root)
                path.write_text(original)

    def test_foreign_signature_checks_cover_the_full_linux_header(self):
        checks = list(native_signature_checks(self.root))
        self.assertEqual(sum("_Generic(" in line for line in checks), len(reviewed_imports(self.root)))
        self.assertIn("_Generic(&runner_listen_for_stop, int32_t (*)(void):", "\n".join(checks))
        self.assertIn("_Generic(&runner_get_env, size_t (*)(const unsigned char *, size_t, unsigned char *, size_t):",
                      "\n".join(checks))
        self.assertIn("_Generic(&runner_restart, void (*)(int32_t):", "\n".join(checks))

    def test_foreign_signature_requires_the_reviewed_slice_mutability(self):
        self.replace("src/linux.rt", "runner_make_temp_dir(buffer: &mut [u8])", "runner_make_temp_dir(buffer: &[u8])")
        with self.assertRaisesRegex(ValueError, "differ from the reviewed"):
            list(native_signature_checks(self.root))

    def test_foreign_signature_refuses_unreviewed_parameter_types(self):
        self.replace("foreign-contracts.txt", "child: i32", "child: i64")
        with self.assertRaisesRegex(ValueError, "Review the parameter types"):
            list(native_signature_checks(self.root))

    def test_foreign_declarations_and_calls_must_be_code(self):
        name = "runner_listen_for_stop"
        self.replace("tests/linux_test.c", "assert(runner_listen_for_stop() == 0);",
                     '/* runner_listen_for_stop() */ puts("runner_listen_for_stop()");')
        with self.assertRaisesRegex(ValueError, f"Missing native tests.*{name}"):
            inventory(self.root)
        self.replace("src/linux.rt", "pub safe fn " + name, "// pub safe fn " + name)
        with self.assertRaisesRegex(ValueError, "Linux declarations differ"):
            inventory(self.root)

    def test_abi_needs_the_named_c_symbol_and_one_reviewed_block(self):
        self.replace("foreign-contracts.txt", "of the symbol `runner_requested_stop`",
                     "of the symbol `runner_take_stop`")
        with self.assertRaisesRegex(ValueError, "Unexpected native contract set"):
            inventory(self.root)
        shutil.copyfile(ROOT / "foreign-contracts.txt", self.root / "foreign-contracts.txt")
        for header in ['// unsafe extern "C" {\nunsafe extern "system" {',
                       'unsafe extern "C" { fn unreviewed();',
                       'unsafe extern "C" { #[link_name = "runner_take_stop"]']:
            with self.subTest(header=header):
                self.replace("src/linux.rt", 'unsafe extern "C" {', header)
                with self.assertRaisesRegex(ValueError, "foreign block"):
                    inventory(self.root)
                shutil.copyfile(ROOT / "src/linux.rt", self.root / "src/linux.rt")

    def test_runtime_trust_checks_apply_even_inside_tests(self):
        path = self.root / "src/main.rt"
        source = path.read_text()
        for edit in ['unsafe /* nested /* comment */ */ {}', 'unsafe\nextern "C" {}',
                     'extern "C" {}', 'unproved fn extra() {}', '#[unproved] fn extra() {}']:
            with self.subTest(edit=edit):
                path.write_text(source + "\n#[test] fn probe() { " + edit + " }\n")
                with self.assertRaisesRegex(ValueError, "runtime attribute|unsafe boundary"):
                    check_runtime(self.root)
        path.write_text(source + '\n// unsafe extern "C" {\n#[test] fn probe() { let s = r#"unsafe {}"#; }\n')
        check_runtime(self.root)

    def test_execution_counts_must_cover_the_reviewed_files_and_symbols(self):
        def write(stem, functions, file=None):
            entry = {"file": str(self.root / (file or f"{stem}.c")), "functions": functions}
            with gzip.open(self.root / f"{stem}.gcov.json.gz", "wt", encoding="utf-8") as stream:
                json.dump({"files": [entry]}, stream)

        rows = [{"name": name, "execution_count": 1} for name in sorted(reviewed_imports(self.root))]
        write("http_process", rows[-1:])
        write("process", rows[:-1])
        self.assertEqual(check_native_coverage(self.root, self.root), len(rows))
        for count in (0, -1, True, "1"):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "did not exercise"):
                write("process", [dict(rows[0], execution_count=count), *rows[1:-1]])
                check_native_coverage(self.root, self.root)
        for functions, message in [(rows[1:-1], "Missing native coverage"), (rows, "Duplicate coverage")]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                write("process", functions)
                check_native_coverage(self.root, self.root)
        write("process", rows[:-1], "other.c")
        with self.assertRaisesRegex(ValueError, "Expected one coverage record"):
            check_native_coverage(self.root, self.root)

    def test_expression_tables_match_sdk_and_both_step_executors(self):
        rules = (self.root / "syntax_rules/src/lib.rt").read_text()
        spec = (self.root / "syntax_rules/specs/Lib.antt").read_text()
        registrations = [
            ("Case", 3, "Byte.MaxValue"), ("Contains", 2, 2), ("EndsWith", 2, 2),
            ("Format", 1, "Byte.MaxValue"), ("Join", 1, 2), ("StartsWith", 2, 2),
            ("ToJson", 1, 1), ("FromJson", 1, 1),
        ]
        sdk = "void AddFunction<T>() {}\n" + "\n".join(
            f'AddFunction<{kind}>("{kind.lower()}", {low}, {high});' for kind, low, high in registrations
        )
        worker = "\n".join(
            f"ExpressionFunctions.Add(new FunctionInfo<{kind}Function>(PipelineTemplateConstants.{kind}, {bounds}));"
            for kind, bounds in [("Always", "0, 0"), ("Success", "0, 0"), ("Failure", "0, 0"),
                                 ("Cancelled", "0, 0"), ("HashFiles", "1, byte.MaxValue")]
        )
        path = f"{EXPRESSIONS}/ExpressionConstants.cs"
        sources = {path: sdk, **dict.fromkeys(STEP_EXECUTORS, worker)}
        check_expression_functions(sources, rules, spec)
        for changed, source, error in [
            (path, sdk.replace('"join", 1, 2', '"join", 1, 3'), "parameter bounds"),
            (path, sdk.replace('"join"', '"splice"'), "spelling or dispatch"),
            (path, sdk.replace('AddFunction<Join>("join", 1, 2)', 'AddFunction<ToJson>("tojson", 1, 1)'),
             "SDK expression function"),
            (STEP_EXECUTORS[1], worker.replace("byte.MaxValue", "10"), "worker expression"),
        ]:
            with self.assertRaisesRegex(ValueError, error):
                check_expression_functions({**sources, changed: source}, rules, spec)

    def test_lexer_binds_both_suffixes_and_literal_precedence(self):
        spec = (self.root / "syntax_rules/specs/Lib.antt").read_text()
        names = {"Null": "null", "True": "true", "False": "false", "NaN": "NaN", "Infinity": "Infinity"}
        constants = "\n".join(f'String {name} = "{text}";' for name, text in names.items())
        predecessors = ("TokenKind.EndGroup, TokenKind.EndParameters, TokenKind.EndIndex, "
                        "TokenKind.Wildcard, TokenKind.PropertyName, TokenKind.NamedValue")
        lexer = "\n".join([
            "private Token ReadKeywordToken()", "return CreateToken(TokenKind.PropertyName, str, startIndex);",
            *(f"str.Equals(ExpressionConstants.{name}, StringComparison.Ordinal)" for name in names),
            "return CreateToken(TokenKind.Function, str, startIndex);",
            "return CreateToken(TokenKind.NamedValue, str, startIndex);", "private Token ReadStringToken()",
            *(f"case TokenKind.{kind}:\n legal = CheckLastToken({predecessors});\n break;"
              for kind in ["StartIndex", "Dereference"]),
        ])
        check_expression_lexer(lexer, constants, spec)
        for changed in [
            lexer.replace("Kind.EndIndex", "Kind.String", 1),
            lexer.replace("Kind.NamedValue);", "Kind.True);"),
            lexer.replace("Kind.PropertyName, str", "Kind.Function, str"),
            lexer.replace("StringComparison.Ordinal)", "StringComparison.OrdinalIgnoreCase)", 1),
            lexer.replace("Constants.False", "Constants.True"),
        ]:
            with self.assertRaises(ValueError):
                check_expression_lexer(changed, constants, spec)
        with self.assertRaises(ValueError):
            check_expression_lexer(lexer, constants.replace('"NaN"', '"nan"'), spec)
        with self.assertRaises(ValueError):
            check_expression_lexer(lexer, constants, spec.replace("110, 117, 108, 108", "110, 117, 108, 109"))

    def test_manifest_names_and_handler_membership_follow_schema(self):
        def mapping(names):
            return {"mapping": {"properties": dict.fromkeys(names.split(), "non-empty-string")}}

        definitions = {
            "action-root": mapping("name description inputs runs outputs"),
            "runs": {"one-of": ["container-runs", "node-runs", "plugin-runs", "composite-runs"]},
            "container-runs": mapping("using image entrypoint args env pre-entrypoint pre-if post-entrypoint post-if"),
            "node-runs": mapping("using main pre pre-if post post-if"),
            "plugin-runs": mapping("plugin"),
            "composite-runs": mapping("using steps"),
            "composite-steps": {"sequence": {"item-type": "composite-step"}},
            "composite-step": {"one-of": ["run-step", "uses-step"]},
            "run-step": mapping("name id if run shell env continue-on-error working-directory"),
            "uses-step": mapping("name id if uses continue-on-error with env"),
            "inputs": {"mapping": {"loose-key-type": "non-empty-string", "loose-value-type": "input"}},
            "input": {"mapping": {"properties": {"default": "input-default-context"},
                                  "loose-key-type": "non-empty-string", "loose-value-type": "any"}},
            "input-default-context": {"string": {}, "context": [
                "github", "strategy", "matrix", "job", "runner", "hashFiles(1,255)",
            ]},
            "outputs": {"mapping": {"loose-key-type": "non-empty-string", "loose-value-type": "output-definition"}},
            "output-definition": {"mapping": {"properties": {"description": "string", "value": "output-value"}}},
            "output-value": {"context": ["github", "strategy", "matrix", "steps", "inputs", "job", "runner", "env"],
                             "string": {}},
            "container-runs-env": {"context": ["inputs"],
                                   "mapping": {"loose-key-type": "non-empty-string", "loose-value-type": "string"}},
        }
        for name, required in (("run-step", ["run", "shell"]), ("uses-step", ["uses"])):
            for key in required:
                definitions[name]["mapping"]["properties"][key] = {"type": "string", "required": True}
        definitions["action-root"]["mapping"].update({"loose-key-type": "non-empty-string", "loose-value-type": "any"})
        spec = (self.root / "manifest_rules/specs/Lib.antt").read_text()
        check_action_schema(definitions, spec)
        for name, key, value in [
            ("input", "mapping", {"properties": {"Default": "input-default-context"}}),
            ("inputs", "mapping", {"loose-key-type": "string", "loose-value-type": "input"}),
            ("input-default-context", "context", ["github", "env", "hashFiles(1,255)"]),
            ("input-default-context", "context", ["github", "strategy", "matrix", "job", "runner"]),
            ("output-definition", "mapping", {"properties": {"value": "output-value"}}),
            ("container-runs-env", "context", ["inputs", "env"]),
            ("output-value", "context", ["inputs", "hashFiles(1,255)"]),
        ]:
            with self.subTest(schema=name), self.assertRaisesRegex(ValueError, "Review"):
                check_action_schema({**definitions, name: {**definitions[name], key: value}}, spec)
        for before, after in [
            ("114, 117, 110, 115", "82, 85, 78, 83"),
            ("109, 97, 105, 110", "77, 65, 73, 78"),
            ("run_member Node Main", "run_member Node Image"),
            ("run_member _ _ = false", "run_member _ _ = true"),
            ("115, 104, 101, 108, 108", "83, 72, 69, 76, 76"),
            (" && shell &&", " && not shell &&"),
            (" && not arguments", ""),
            (" && not directory", ""),
            (" OutputValue UnknownOutputField", " OutputDescription UnknownOutputField"),
        ]:
            with self.subTest(change=after), self.assertRaisesRegex(ValueError, "ordinal names|handler membership|step requirements"):
                check_action_schema(definitions, spec.replace(before, after))
        for name, key in (("run-step", "with"), ("uses-step", "shell"), ("uses-step", "working-directory")):
            props = definitions[name]["mapping"]["properties"]
            props[key] = "string"
            with self.subTest(extra=key), self.assertRaisesRegex(ValueError, "step requirements"):
                check_action_schema(definitions, spec)
            del props[key]
        shell = definitions["run-step"]["mapping"]["properties"]["shell"]
        shell["required"] = False
        with self.assertRaisesRegex(ValueError, "step requirements"):
            check_action_schema(definitions, spec)
        shell["required"] = True
        definitions["node-runs"]["mapping"]["properties"]["plugin"] = "non-empty-string"
        with self.assertRaisesRegex(ValueError, "handler membership"):
            check_action_schema(definitions, spec)

    def test_output_schema_requires_nonempty_keys(self):
        schema = {
            "job-outputs": {"mapping": {"loose-key-type": "non-empty-string", "loose-value-type": "string-runner-context"}},
            "non-empty-string": {"string": {"require-non-empty": True}},
        }
        check_output_schema(schema)
        schema["non-empty-string"]["string"]["require-non-empty"] = False
        with self.assertRaisesRegex(ValueError, "job output name"):
            check_output_schema(schema)

    def test_missing_proof_origin(self):
        cases = inventory(self.root)
        with self.assertRaisesRegex(ValueError, "Review proof sources"):
            check_coverage([case for case in cases if case.function != "request_target"])

    def test_resolved_names_and_v14_aliases_must_come_from_the_same_type(self):
        spec = (self.root / "exception_rules/specs/Lib.antt").read_text()
        name = "AccessDeniedException"
        alias = f"GitHub.DistributedTask.WebApi.{name}, example, Version=14.0.0.0"
        source = ('namespace GitHub.DistributedTask.WebApi\n'
                  f'[ExceptionMapping("0.0", "3.0", "{name}", "{alias}")]\nclass {name} {{}}')
        args = {"example.cs": source}, {"example.cs": [name]}
        check_exception_names(spec, f'"{alias}"', *args)
        with self.assertRaisesRegex(ValueError, "v14 exception mapping"):
            check_exception_names(spec, "", *args)
        with self.assertRaisesRegex(ValueError, "resolved exception name"):
            check_exception_names(spec.replace("eqb kind 2)", "eqb kind 3)"), f'"{alias}"', *args)

    def test_wire_tag_change_needs_a_matching_proposition(self):
        rules = (self.root / "syntax_rules/src/lib.rt").read_text()
        original = "internal const Int32 String = 0;"
        arguments = ("type.cs", "context_token_kind", {"String": "STRING"}, rules)
        check_tags(original, *arguments)
        with self.assertRaisesRegex(ValueError, "missing proof"):
            check_tags(original.replace("0", "2"), *arguments)
        with self.assertRaisesRegex(ValueError, "review the set"):
            check_tags(original + "internal const Int32 NewKind = 6;", *arguments)

    def test_legacy_task_result_checks_wire_name_and_code(self):
        members = ["Succeeded", "SucceededWithIssues", "Failed", "Canceled", "Skipped", "Abandoned"]
        source = "\n".join(f"[EnumMember] {name} = {code}," for code, name in enumerate(members))
        dispatch = (self.root / "wire_rules/specs/Lib.antt").read_text()
        check_legacy_result(source, dispatch)
        for change in (source.replace("WithIssues", "withissues"), source.replace("Canceled = 3", "Canceled = 8"),
                       source + "\n[EnumMember] Extra = 6,"):
            with self.assertRaisesRegex(ValueError, "Review TaskResult"):
                check_legacy_result(change, dispatch)

    def test_results_checks_switch_fallthrough_and_wire_codes(self):
        client = """
            case TimelineRecordState.Pending: return Status.StatusPending;
            case TimelineRecordState.Completed: return Status.StatusCompleted;
            case TimelineRecordState.InProgress: return Status.StatusInProgress;
            case TaskResult.Succeeded:
            case TaskResult.SucceededWithIssues: return Conclusion.ConclusionSuccess;
            case TaskResult.Failed: return Conclusion.ConclusionFailure;
            case TaskResult.Canceled: return Conclusion.ConclusionCancelled;
            case TaskResult.Skipped: return Conclusion.ConclusionSkipped;
        """
        contracts = """
            StatusPending = 5, StatusCompleted = 6, StatusInProgress = 3,
            ConclusionSuccess = 2, ConclusionFailure = 3, ConclusionCancelled = 4, ConclusionSkipped = 7,
        """
        rules = (self.root / "wire_rules/specs/Lib.antt").read_text()
        check_results(client, contracts, rules)
        for switched, changed in [
            (client.replace("Conclusion.ConclusionSuccess", "Conclusion.ConclusionFailure"), contracts),
            (client.replace("case TaskResult.SucceededWithIssues:", ""), contracts),
            (client, contracts.replace("StatusPending = 5", "StatusPending = 50")),
        ]:
            with self.assertRaisesRegex(ValueError, "Review"):
                check_results(switched, changed, rules)

    def test_orphan_module(self):
        (self.root / "src/detached.rt").touch()
        with self.assertRaisesRegex(ValueError, "Unaccounted Rattle sources"):
            inventory(self.root)

    def test_unproved(self):
        self.replace("policy/BUILD.bazel", "proved = True", "proved = False")
        with self.assertRaisesRegex(ValueError, "must be proved"):
            inventory(self.root)

    def test_manifest_derives_cannot_move_to_another_enum(self):
        self.replace("manifest_rules/src/lib.rt", "pub enum RunField {", "pub enum OtherField {")
        with self.assertRaisesRegex(ValueError, "derive target"):
            inventory(self.root)

    def test_enum_derives_are_scoped(self):
        self.replace("outcome_rules/src/lib.rt", "#[derive(Drop)]\npub enum StepConclusion",
                     "#[derive(Drop)]\npub enum DifferentType")
        with self.assertRaisesRegex(ValueError, "derive target"):
            inventory(self.root)

    def test_changed_foreign_allowlist(self):
        self.replace("BUILD.bazel", "runner::linux::runner_get_env", "runner::linux::runner_new")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            inventory(self.root)

    def test_contract_mutation(self):
        self.replace("policy/mutations.json", '"original": "    active < limit"',
                     '"original": "ensures capacity"')
        with self.assertRaisesRegex(ValueError, "one edit in the function body"):
            inventory(self.root)

    def check_cases(self, crate):
        _, calls = check_runtime(self.root)
        check_library(self.root, crate, calls)

    def test_named_postconditions_exclude_comments_and_strings(self):
        contract = ('// ensures ignored { true }\n'
                    'ensures valid { s ≡ "ensures fake { true }" }\n'
                    '/* ensures synthetic { false } */')
        self.assertEqual(list(postconditions(contract)), ["valid"])
        with self.assertRaisesRegex(ValueError, "Repeated postcondition"):
            postconditions(contract + "\nensures valid { true }")
        with self.assertRaisesRegex(ValueError, "name for each postcondition"):
            postconditions(contract + "\nensures { true }")

    def test_every_postcondition_needs_its_own_target(self):
        path = self.root / "boundary/mutations.json"
        cases = json.loads(path.read_text())
        # Even with the other branches tested, removing just this goal must fail.
        cases = [c for c in cases if (c["function"], c["clause"]) != ("flag_word", "no")]
        path.write_text(json.dumps(cases))
        with self.assertRaisesRegex(ValueError, "boundary::flag_word.*no"):
            self.check_cases("boundary")

    def test_two_cases_cannot_generate_the_same_program(self):
        path = self.root / "boundary/mutations.json"
        cases = json.loads(path.read_text())
        cases.append({**next(c for c in cases if c["function"] == "flag_word" and c["clause"] == "no"),
                      "clause": "yes"})
        path.write_text(json.dumps(cases))
        with self.assertRaisesRegex(ValueError, "duplicate mutated source"):
            self.check_cases("boundary")

    def test_fallback_diagnostic_must_come_from_the_target_clause(self):
        self.replace("policy/mutations.json", "result + 5328 ≡ 100 * a + 10 * b + c⟧",
                     "result + 5328 ≡ 100 * a + 9 * b + c⟧")
        with self.assertRaisesRegex(ValueError, "expected diagnostic.*clause"):
            self.check_cases("policy")

    def test_new_named_guarantee_needs_a_regression(self):
        self.replace("boundary/src/lib.rt", "    ensures yes { bytes.now",
                     "    ensures new_rule { result ≡ result }\n    ensures yes { bytes.now")
        with self.assertRaisesRegex(ValueError, "boundary::flag_word.*new_rule"):
            self.check_cases("boundary")

    def test_removed_production_call(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with self.assertRaisesRegex(ValueError, "no production call"):
            inventory(self.root)

    def test_other_calls_cannot_stand_in_for_the_named_library(self):
        path = self.root / "src/http.rt"
        original = path.read_text()
        for replacement in ("other::http_status(", "other::policy::http_status(",
                            "other :: policy::http_status(", "response.http_status("):
            with self.subTest(replacement=replacement):
                path.write_text("use policy::http_status;\n" +
                                original.replace("policy::http_status(", replacement))
                with self.assertRaisesRegex(ValueError, "policy::http_status: no production call"):
                    self.check_cases("policy")

    def test_qualified_call_may_contain_whitespace_and_comments(self):
        self.replace("src/http.rt", "policy::http_status(", "policy /* status */ ::\n    http_status (")
        self.check_cases("policy")

    def test_non_code_and_tests_cannot_stand_in_for_a_call(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with (self.root / "src/http.rt").open("a") as source:
            source.write('\nconst A: &str = "policy::http_status("; // policy::http_status(\n'
                         'const B: &str = r#"policy::http_status("#;\n'
                         '/* policy::http_status( */\n'
                         '#[test]\nfn pretend_call() {\n    policy::http_status(0);\n}\n')
        with self.assertRaisesRegex(ValueError, "no production call"):
            inventory(self.root)

    def test_test_only_calls_do_not_depend_on_brace_layout(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with (self.root / "src/http.rt").open("a") as source:
            source.write('\n#[test]\nfn compact() { policy::http_status(200); }\n'
                         '#[test]\nfn indented() {\n'
                         '    if true { let brace = "}"; } // }\n'
                         '    policy::http_status(200);\n    }\n')
        with self.assertRaisesRegex(ValueError, "no production call"):
            inventory(self.root)

    def test_real_call_after_a_compact_test_still_counts(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with (self.root / "src/http.rt").open("a") as source:
            source.write('\n#[test] fn compact() { if true {} }\n'
                         'fn actual() {\n    policy::http_status(200);\n}\n')
        self.assertTrue(inventory(self.root))

    def test_nested_comments_are_not_production_calls(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with (self.root / "src/http.rt").open("a") as source:
            source.write('\n/* outer /* inner */ policy::http_status(200); */\n')
        with self.assertRaisesRegex(ValueError, "no production call"):
            inventory(self.root)

    def test_only_balanced_test_bodies_and_comments_can_be_skipped(self):
        for text, error in [
                ("#[test] fn missing() { if true {}", "Unclosed"),
                ("/* outer /* inner */", "Unclosed"),
                ("#[test] const NAME: u32 = 1;", "Expected a function")]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, error):
                production_code(text)
        code = production_code('let example = br##"a" /* #[test] }"##; policy::http_status(200);')
        self.assertIn("policy::http_status(200)", code)

    def test_verified_decisions_in_other_modules_are_insufficient(self):
        # Keep every existing production call. An additional reachable module
        # must still have a verified decision of its own.
        with (self.root / "src/main.rt").open("a") as main:
            main.write("\nmod unchecked_report;\n")
        (self.root / "src/unchecked_report.rt").write_text("pub fn accept() -> bool { true }\n")
        with self.assertRaisesRegex(ValueError, "without any verified decision.*unchecked_report"):
            inventory(self.root)

    def test_new_assumption(self):
        with (self.root / "proofs/Lib.antt").open("a") as proof:
            proof.write("\npub axiom extra : Bool\n")
        with self.assertRaisesRegex(ValueError, "logical assumption"):
            inventory(self.root)


class CompletionSourceTests(unittest.TestCase):
    LOOP = """
        int attempts = 5;
        while (attempts-- > 0)
        {
            try { await Finish(); return; }
            catch (NoSuchJob) { return; }
            catch (Exception ex)
            {
                errors.Add(ex);
                await Task.Delay(TimeSpan.FromSeconds(5));
            }
        }
        throw new AggregateException(exceptions);
    """

    def test_terminal_action_and_unconditional_final_delay(self):
        self.assertEqual(completion_catches(self.LOOP, "attempts", ("return;",)), [["NoSuchJob"]])
        for old, change, message in [
            ("attempts = 5", "attempts = 4", "retry count"),
            ("(NoSuchJob) { return;", "(NoSuchJob) { continue;", "terminal completion"),
            ("catch (NoSuchJob)", "catch (NoSuchJob) when (enabled)", "terminal completion"),
            ("FromSeconds(5)", "FromSeconds(4)", "delay"),
            ("await Task.Delay", "if(attempts > 0) await Task.Delay", "delay"),
            ("errors.Add(ex);", "errors.Add(ex); return;", "delay"),
            ("catch (Exception ex)", "catch (Terminal ex)", "generic completion"),
        ]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                completion_catches(self.LOOP.replace(old, change), "attempts", ("return;",))


class ActionIdentityTests(unittest.TestCase):
    def test_both_input_paths_follow_selection_and_reset(self):
        action = """ExecutionContext.WriteWebhookPayload();
if (Action.Reference is Pipelines.RepositoryPathReference repoPathReferenceAction &&
    !string.Equals(repoPathReferenceAction.RepositoryType, Pipelines.PipelineConstants.SelfAlias, StringComparison.OrdinalIgnoreCase))
{
    ExecutionContext.SetGitHubContext("action_repository", repoPathReferenceAction.Name);
    ExecutionContext.SetGitHubContext("action_ref", repoPathReferenceAction.Ref);
}
else
{
    ExecutionContext.SetGitHubContext("action_repository", null);
    ExecutionContext.SetGitHubContext("action_ref", null);
}
fileCommandManager.InitializeFiles(ExecutionContext, null);
inputs = EvaluateStepInputs(stepHost);
inputs = templateEvaluator.EvaluateStepInputs(Action.Inputs, context, functions);
"""
        check_action_identity(action)
        for change in (action.replace("!string.Equals", "string.Equals"),
                       action.replace("repoPathReferenceAction.Ref", "repoPathReferenceAction.Name"),
                       action.replace('"action_ref", null', '"action_repository", null'),
                       action.replace("EvaluateStepInputs(stepHost)", "Other(stepHost)"),
                       "inputs = EvaluateStepInputs(stepHost);\n" + action):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Review action"):
                check_action_identity(change)


class HookOrderTests(unittest.TestCase):
    def test_hook_order_detects_a_move_even_if_every_anchor_remains(self):
        sources = {path: "\n".join(steps) for path, *steps in HOOK_ORDER}
        check_hook_order(sources)
        for path, *steps in HOOK_ORDER:
            for i in range(1, len(steps)):
                moved = steps.copy()
                moved[i - 1], moved[i] = moved[i], moved[i - 1]
                with self.subTest(path=path, moved=steps[i]), self.assertRaisesRegex(ValueError, "Review job hook"):
                    check_hook_order({**sources, path: "\n".join(moved)})


class EnvironmentComparerTests(unittest.TestCase):
    def test_background_grouping_does_not_redefine_the_linux_environment(self):
        creation = ("if (isBackground) { child.DeferredEnvironmentVariables = "
                    "new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase); }")
        getter = ("EnvironmentVariableKeyComparer { case Constants.OSPlatform.Linux: "
                  "case Constants.OSPlatform.OSX: return StringComparer.Ordinal; }")
        check_environment_comparers(creation, getter)
        for change in (creation.replace("IgnoreCase", ""), creation.replace("isBackground", "!isBackground")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "background environment"):
                check_environment_comparers(change, getter)
        with self.assertRaisesRegex(ValueError, "Linux environment"):
            check_environment_comparers(creation, getter.replace("Ordinal;", "OrdinalIgnoreCase;"))


class RawResponseTests(unittest.TestCase):
    def test_reader_ignores_only_reader_errors_and_empty_polls_do_not_dispatch(self):
        client = """protected async Task<T> ReadContentAsAsync<T>(object response) {
            try { if (wrapped) {} else if (isJson) {
                return await ReadJsonContentAsync<T>(response, cancellationToken).ConfigureAwait(false);
            } } catch (JsonReaderException) {
                // Ignored
            }
            return default(T);
        } protected virtual async Task<T> ReadJsonContentAsync<T>("""
        broker = """message = await _brokerServer.GetRunnerMessageAsync(_getMessagesTokenSource.Token);
            if (message == null) { continue; }
            return message;"""
        check_raw_reader(client, broker)
        for changed in (client.replace("JsonReaderException", "Exception"),
                        client.replace("// Ignored", "throw;"),
                        client.replace("if (isJson)", "if (true)")):
            with self.assertRaisesRegex(ValueError, "raw client default"):
                check_raw_reader(changed + client, broker)
        for branch in ("break;", "failures = 0; continue;"):
            with self.assertRaisesRegex(ValueError, "null broker"):
                check_raw_reader(client, broker.replace("continue;", branch) + broker)


class PathContextTests(unittest.TestCase):
    def test_results_failure_and_order_guards(self):
        handler = ("catch (Exception ex) { _resultsServiceExceptionsCount++; "
                   "if (!_resultsServiceOnly && _resultsServiceExceptionsCount > 3) "
                   "{ _resultsClientInitiated = false; } }")
        queue = ("int _resultsServiceExceptionsCount = 0; await UploadResultsJobLogFile(file)" + handler +
                 "await _resultsServer.UpdateResultsWorkflowStepsAsync(" + handler)
        reserve = "ChangeOrder = m_changeIdCounter++,"
        client = ('String.Equals(r.RecordType, "Task", StringComparison.Ordinal) '
                  "stepRecords.GroupBy(r => r.ParentId) " + reserve +
                  " foreach (var request in stepUpdateRequests) await SendRequest<StepsUpdateRequest>")
        check_results_delivery(queue, client)
        for changed in (queue + "_resultsServiceExceptionsCount = 0;", queue.replace("> 3", "> 2", 1),
                        queue.replace("_resultsClientInitiated = false;", "", 1)):
            with self.assertRaisesRegex(ValueError, "Review Results"):
                check_results_delivery(changed, client)
        with self.assertRaisesRegex(ValueError, "Review Results step ordering"):
            check_results_delivery(queue, client.replace(reserve, "") + reserve)

    def test_github_context_order(self):
        token = 'githubContext["token"] = githubAccessToken;'
        job = 'if (!string.IsNullOrEmpty(githubJob)) githubContext["job"] = something;'
        overlay = ('foreach (var pair in githubDictionary) githubContext[pair.Key] = pair.Value;'
                   ' ExpressionValues["github"] = githubContext;')
        execution = token + job + overlay

        def assignments(*names):
            return "".join(f'context.SetGitHubContext("{key}", value);' for key in names)

        fields = assignments("workspace", "server_url", "api_url", "graphql_url")
        environment = "templateEvaluator.EvaluateStepEnvironment("
        check_github_context(execution, fields + environment)
        for setup, extension in [
            (job + token + overlay, fields + environment),
            (token + overlay + job, fields + environment),
            (execution, environment + fields),
            (execution, assignments("workspace", "api_url", "graphql_url", "server_url") + environment),
        ]:
            with self.assertRaisesRegex(ValueError, "GitHub context order"):
                check_github_context(setup, extension)

    def test_job_context_operation_order_is_part_of_the_source_contract(self):
        service = 'var service = new DictionaryContextData() { ["id"]=id, ["ports"]=ports, ["network"]=pool };'
        network = 'ctx.JobContext.Container["network"] = pool;'
        identifier = 'ctx.JobContext.Container["id"] = id;'
        init = "jobContext.InitializeJob(); jobExtension.InitializeJob();"
        run = "stepsRunner.RunAsync();"
        docker, hook = network + service + identifier, identifier + network + service
        check_job_context(docker, hook, init + run)
        for changed in [(hook, hook, init + run), (docker, docker, init + run),
                        (docker.replace("ports", "alias"), hook, init + run), (docker, hook, run + init)]:
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "Review"):
                check_job_context(*changed)

    def test_command_table_rejects_reclassified_handlers(self):
        group = 'case "GitHub.Runner.Worker.IActionCommandExtension":\n'
        for name in ("Mask", "Notice"):
            group += f'Add<T>(extensions, "GitHub.Runner.Worker.{name}CommandExtension, Runner.Worker");\n'
        commands = '''public sealed class MaskCommandExtension : RunnerService, IActionCommandExtension
    {
        public string Command => "add-mask";
        public bool OmitEcho => true;
    }
    public sealed class NoticeCommandExtension : IssueCommandExtension
    {
        public override string Command => "notice";
    }
    public abstract class IssueCommandExtension : RunnerService, IActionCommandExtension
    {
        public bool OmitEcho => true;
    }'''
        policy = ('if name == "stop-commands" { return 2; } if name == "add-mask" { return 3; } '
                  'if name == "notice" { return 4; }')
        check_command_table(group, commands, policy)
        for changed in [(group.replace("NoticeCommandExtension", "NewCommandExtension"), commands, policy),
                        (group, commands.replace("true", "false", 1), policy),
                        (group, commands.replace("true", "false"), policy),
                        (group, commands, policy.replace("return 4;", "return 5;")),
                        (group, commands, policy + policy)]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                check_command_table(*changed)

    def test_relative_annotation_path_keeps_the_exact_match_distinct(self):
        translate = 'file = container.TranslateToHostPath(file);'
        relative = 'IOUtil.MakeRelative(file, repoPath) !string.Equals(relativeSourcePath, file,'
        repo = 'command.Properties["repo"] = repoName;'
        file = ('if (!string.IsNullOrEmpty(relativeSourcePath)) '
                'command.Properties[IssueCommandProperties.File] = relativeSourcePath.Replace(')
        commands = translate + relative + repo + file
        base = 'string MakeRelative( !path.StartsWith(folder, return path; path.Length == folder.Length return string.Empty;'
        slash = 'folder[folder.Length - 1] return path.Substring(folder.Length);'
        child = 'path[folder.Length] return path.Substring(folder.Length + 1);'
        paths = base + slash + child + 'return path;'
        check_annotation_projection(commands, paths)
        for changed in [(relative + translate + repo + file, paths), (translate + relative + file + repo, paths),
                        (commands, base + child + slash + 'return path;')]:
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "annotation path order"):
                check_annotation_projection(*changed)

    def test_container_root_precedence_is_checked_even_if_all_paths_are_present(self):
        work, tools, externals = [
            f'_pathMappings.Add(new PathMapping(hostContext.GetDirectory(WellKnownDirectory.{name}), "{root}"));'
            for name, root in [("Work", "/__w"), ("Tools", "/__t"), ("Externals", "/__e")]
        ]
        roots = work + tools + externals
        home = 'container.AddPathTranslateMapping(tempHomeDirectory, "/github/home");'
        workflow = 'container.AddPathTranslateMapping(tempWorkflowDirectory, "/github/workflow");'
        check_job_mounts(roots, home + workflow)
        for changed in [(tools + work + externals, home + workflow), (roots, workflow + home),
                        (roots.replace("/__e", "/__w"), home + workflow), (roots, home + workflow + home)]:
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "Review"):
                check_job_mounts(*changed)

    def test_input_context_is_cloned_before_projection(self):
        source = """static DictionaryContextData GetExpressionValues() {
            if (stepHost is ContainerStepHost) {
                var expressionValues = context.ExpressionValues.Clone() as DictionaryContextData;
                context.UpdatePathsInExpressionValues("github", expressionValues, stepHost);
                context.UpdatePathsInExpressionValues("runner", expressionValues, stepHost);
                return expressionValues;
            }
        }
        static void ResolvePathsInExpressionValuesDictionary() {
            if (key == PipelineTemplateConstants.HostWorkspace) { continue; }
            if (dict[key] is StringContextData) { }
        }"""
        check_input_paths(source)
        for old, new in [(".Clone()", ""), ('"runner"', '"env"'), ("continue;", "break;")]:
            with self.subTest(change=old), self.assertRaisesRegex(ValueError, "Review"):
                check_input_paths(source.replace(old, new) + source)


class ConsoleTests(unittest.TestCase):
    def test_feed_method_cannot_borrow_an_identical_later_route(self):
        client = """public virtual async Task AppendTimelineRecordFeedAsync(
            new HttpMethod("POST");
            Guid locationId = new Guid("aa55");
            timelineId = timelineId, recordId = recordId };
            new ObjectContent<TimelineRecordFeedLinesWrapper>(lines, new VssJsonMediaTypeFormatter(true))
            version: new ApiResourceVersion(5.1, 1)
            return;"""
        runner = 'const FEED_LOCATION_ID: &str = "aa55"; const TASK_API_VERSION: &str = "5.1-preview.1";'
        check_feed_method(client, runner)
        for fragment in ("POST", "aa55", "recordId = recordId", "true", "5.1, 1"):
            with self.assertRaisesRegex(ValueError, "timeline feed"):
                check_feed_method(client.replace(fragment, "changed") + client, runner)
        with self.assertRaisesRegex(ValueError, "timeline feed"):
            check_feed_method(client, runner.replace("aa55", "aa54"))


class RenewalTests(unittest.TestCase):
    def test_legacy_grant_cannot_reuse_the_raw_service_trace_or_read_a_later_expiry(self):
        before = "private async Task RenewJobRequestAsync(IRunnerServer server) {"
        after = "} private void UpdateAgentNameIfNeeded(string name) {}"
        read = 'Trace.Info($"Successfully renew job request {requestId}, job is valid till {request.LockedUntil.Value}");'
        send = "request = await runnerServer.RenewAgentRequestAsync();"
        grant = "if (!firstJobRequestRenewed.Task.IsCompleted) firstJobRequestRenewed.TrySetResult(0);"
        rename = "UpdateAgentNameIfNeeded(request.ReservedAgent?.Name);"
        restore = "if (encounteringError > 0) encounteringError = 0; " \
                  "runnerServer.SetConnectionTimeout(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(60));"
        retry = """catch (Exception ex) {
            encounteringError++;
            if (firstRenewRetryLimit-- > 0) {}
            remainingTime = request.LockedUntil.Value + TimeSpan.FromMinutes(5) - DateTime.UtcNow;
            if (remainingTime > TimeSpan.Zero) {
                if (encounteringError > 5) {}
                await runnerServer.RefreshConnectionAsync(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(30));
                await HostContext.Delay(delayTime, token);
            }
        }"""
        source = "\n".join((before, send, read, grant, rename, restore, retry, after))
        check_lease_order(source)
        for old, new in [
            (read, read.replace(".Value", "")),
            (read + "\n" + grant, grant + "\n" + read),
            (rename + "\n" + restore, restore + "\n" + rename),
            ("remainingTime >", "remainingTime >="),
            ("encounteringError > 5", "encounteringError >= 5"),
            ("delayTime, token", "remainingTime, token"),
        ]:
            changed = source.replace(old, new)
            self.assertNotEqual(source, changed)
            with self.subTest(change=new), self.assertRaisesRegex(ValueError, "pool renewal order"):
                check_lease_order(read + changed + read)

    def test_tool_cache_precedence_and_runner_context_order(self):
        host = """
            case WellKnownDirectory.Tools:
                path = Environment.GetEnvironmentVariable("RUNNER_TOOL_CACHE") ??
                       Environment.GetEnvironmentVariable("RUNNER_TOOLSDIRECTORY") ??
                       Environment.GetEnvironmentVariable("AGENT_TOOLSDIRECTORY") ??
                       Environment.GetEnvironmentVariable(Constants.Variables.Agent.ToolsDirectory);
                if (string.IsNullOrEmpty(path)) {
                    path = Path.Combine( GetDirectory(WellKnownDirectory.Work), Constants.Path.ToolDirectory);
                }
                break;
        """
        worker = """
            jobContext.InitializeJob(message, cancellation);
            if (jobContext.Global.WriteDebug) { jobContext.SetRunnerContext("debug", "1"); }
            jobContext.SetRunnerContext("os", os);
            jobContext.SetRunnerContext("arch", arch);
            jobContext.SetRunnerContext("name", name);
            if (jobContext.Global.Variables.TryGetValue(WellKnownDistributedTaskVariables.RunnerEnvironment, out var runnerEnvironment))
                jobContext.SetRunnerContext("environment", runnerEnvironment);
            string toolsDirectory = HostContext.GetDirectory(WellKnownDirectory.Tools);
            Directory.CreateDirectory(toolsDirectory);
            jobContext.SetRunnerContext("tool_cache", toolsDirectory);
            _tempDirectoryManager.InitializeTempDirectory(jobContext);
            jobSteps = await jobExtension.InitializeJob(jobContext, message);
        """
        check_runner_startup(host, worker)
        for key in ("RUNNER_TOOL_CACHE", "RUNNER_TOOLSDIRECTORY", "AGENT_TOOLSDIRECTORY",
                    "Constants.Variables.Agent.ToolsDirectory", "string.IsNullOrEmpty"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "tools directory fallback"):
                check_runner_startup(host.replace(key, "other"), worker)
        with self.assertRaisesRegex(ValueError, "context field order"):
            check_runner_startup(host, worker.replace('"arch"', '"other"'))
        with self.assertRaisesRegex(ValueError, "runner setup order"):
            check_runner_startup(host, worker.replace("InitializeTempDirectory", "Other"))


class NegativeTests(unittest.TestCase):
    def test_mutation_packages_are_isolated(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / "source"
            root.mkdir()
            scratch = root.parent / "scratch"
            target = mutation_root(root, scratch)
            self.assertEqual(target.parent, scratch)
            with self.assertRaisesRegex(ValueError, "outside"):
                mutation_root(root, root / "scratch")
            with self.assertRaisesRegex(ValueError, "TMPDIR"):
                mutation_root(root, root.parent / "one:two")
            (root / target.name).mkdir()
            with self.assertRaisesRegex(ValueError, "occupied"):
                mutation_root(root, scratch)

    def test_expected_goal_only(self):
        target = "//tmp/case_0:policy"
        case = Mutation("policy", "successful", "sound", "before", "after")
        diagnostic = (f"Checking the theorem of {target} failed:\n"
                      "error: `successful` has goals that its tactic doesn't prove\n"
                      "    goal returns-clause-sound, line 26 : contract\n")
        check_diagnostic(case, target, diagnostic)
        for wrong in (diagnostic.replace("sound", "complete"), diagnostic.replace("successful", "other"),
                      diagnostic.replace(target, "//tmp/case_1:policy"), "error: type mismatch\n",
                      diagnostic + "error: unrelated error\n"):
            with self.subTest(diagnostic=wrong), self.assertRaises(ValueError):
                check_diagnostic(case, target, wrong)

    def test_diagnostic_text_cannot_override_a_different_named_goal(self):
        # The success and continued branches have the same result.
        target = "//tmp/case_0:outcome_rules"
        expected = "result ≡ types.SuccessConclusion⟧"
        case = Mutation("outcome_rules", "step_conclusion", "continued", "before", "after", expected)
        diagnostic = (f"Checking the theorem of {target} failed:\n"
                      "error: `step_conclusion` has goals that its tactic doesn't prove\n"
                      f"    goal returns, line 26 : ⟦{expected}\n")
        check_diagnostic(case, target, diagnostic)
        check_diagnostic(case, target, diagnostic.replace("returns,", "returns-clause-continued,"))
        with self.assertRaisesRegex(ValueError, "different goal"):
            check_diagnostic(case, target, diagnostic.replace("returns,", "returns-clause-success,"))

    def test_regression_cannot_also_break_a_loop_invariant(self):
        target = "//tmp/case_0:policy"
        case = Mutation("policy", "successful", "sound", "before", "after")
        diagnostic = (f"Checking the theorem of {target} failed:\n"
                      "error: `successful` has goals that its tactic doesn't prove\n"
                      "    goal returns-clause-sound, line 26 : contract\n"
                      "    goal preserves_invariant, line 30 : invariant\n")
        with self.assertRaisesRegex(ValueError, "non-return goal"):
            check_diagnostic(case, target, diagnostic)

    def test_build_error_does_not_hide_other_bad_controls_in_the_batch(self):
        cases = [Mutation("policy", "successful", clause, "before", "after")
                 for clause in ("broken", "sound")]
        with patch("proof_negative.subprocess.run") as run:
            run.return_value.returncode = 1
            run.return_value.stdout = (
                "ERROR: Checking the contracts of //runner_proof_mutations/case_0:policy failed:\n"
                "error: syntax error\n"
                "ERROR: Checking the theorem of //runner_proof_mutations/case_1:policy failed:\n"
                "error: `successful` has goals that its tactic doesn't prove\n"
                "    goal returns-clause-other, line 26 : contract\n")
            with self.assertRaisesRegex(ValueError, "syntax error") as result:
                exercise("bazel", [], cases)
        self.assertIn("sound: failed a different goal", str(result.exception))
        self.assertIn("Missing expected proof failures", str(result.exception))


if __name__ == "__main__":
    unittest.main()
