"""Check the source, build graph and regression cases at the proof boundary.

This inventory checks project wiring. The compiler checks the actual MIR,
contracts, imports and tactics. Run from the Runner.Rattle workspace.
"""

import ast
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]

# Retiring a crate or deliberately moving a responsibility must be reviewed.
# New contracts within a crate are discovered directly from the source.
REQUIRED = {
    "archive_rules": ("batch_resolution resolve_key resolve_group "
                      "launch_error resolution_failure transfer_failure extraction_failure action_operation preparation_category action_result "
                      "archive_auth retry_action action_delay member_kind_allowed action_member link_anchor "
                      "is_parent_component size_within_limit"),
    "backoff_rules": ("request_delay acquisition_count acquisition_delay factory_retry factory_timeout lease_timeout "
                      "retryable_status retryable_curl sdk_retry_limit oauth_retryable sdk_resend sdk_delay service_delay"),
    "boundary": ("c_text environment_name config_octet endpoint_text push_argument valid_port decimal_id flag_word "
                 "loopback_ipv4 loopback_host"),
    "child_rules": "node_start_pending cleanup_enabled tracking_match signal_window path_source path_join has_service_runtime has_optional_service_url has_oidc_pair has_cache_mode has_cache_service_v2 runtime_url",
    "command_rules": ("property_format property_start command_route command_echo output_command marker_escape context_unit display_start display_source lf_line_end text_line_end mask_range_valid extend_coverage "
                      "mask_point_valid mask_registration mask_fragment variable_mask starts_mask decode_escape step_summary_action"),
    "container_rules": ("docker_cgroup_tail docker_digit docker_api "
                        "valid_host_path valid_environment_name absolute_script_path volume_form "
                        "hook_reply hook_save hook_container hook_service action_path_match action_mount template_paths template_member job_dictionary job_fields "
                        "job_mount job_path_allowed"),
    "endpoint_rules": "system_vss_connection_name_matches oauth_access_token_is_valid select_unique_system_vss_connection results_target",
    "exception_rules": ("resolve_type canonical_type_key session_expired terminal_action_download_error "
                        "terminal_completion vss_response_type"),
    "file_rules": "finish_status",
    "hosted_rules": "github_fields enterprise_urls enterprise_port github_host pipelines_host broker_host resolve_hosted",
    "registry_rules": "github_registry_destination registry_auth_source",
    "resource_rules": ("alias_match_kind job_alias_route sidecar_fallback service_health service_port_component "
                       "port_declaration container_image_offset container_commands container_selection "
                       "workspace_clean workspace_remove workspace_component"),
    "identity_rules": ("pool_hint pool_match agent_write "
                       "renewal_name registration_fips enabled_flag assertion_mode migrated_oauth enable_auth_migration "
                       "broker_fallback retry_migrated_session broker_failure broker_exception "
                       "valid_pool_id environment_update"),
    "manifest_rules": "root_field run_field run_member step_field step_shape output_field metadata_context docker_binding uses_kind uses_external self_source action_file mapping_offset yaml_keyword yaml_numeric yaml_word yaml_float_word yaml_radix_digit yaml_scientific yaml_tag_matches input_source container_parameter classify_action_handler",
    "outcome_rules": "public_diagnostic job_completion step_context output_key publication finalization_failed evaluate_continue step_outcome step_conclusion report_status "
                     "status_function status_value condition_gate",
    "matcher_rules": "advance_action coordinate position keep_partial stream_slot reset_on_gap reset_other_owner",
    "policy": "http_status successful refresh_broker_token timeout_seconds "
              "unhandled_exit can_start may_terminate single_job completed_exit version_exit",
    "record_rules": "recover_logs recovery_target guid hex_field text_field artifact_ordinal artifact_scheme artifact_digest annotation_cut annotation_fields annotation_axis annotation_columns annotation_numbers "
                    "annotation_log_line_fallback issue_owner retain_issue issue_category annotation_message annotation_path step_telemetry step_issue issue_fits step_seconds",
    "service_rules": "request_target directory_length acquisition_target response_accepted terminal_error retry_request "
                     "retry_operation completion_delay initial_dispatch renewal_due "
                     "legacy_lease_action legacy_renewal_fault legacy_renewal_delay",
    "stream_rules": "record_tag record_source line_fits frame_fits complete_prefix console_admit console_take console_batch console_clip utf16_prefix console_rest console_retire console_scheme node_argv",
    "syntax_rules": "hex_digit hex_quad surrogate_pair depth_exceeded should_evaluate_right "
                    "context_token_kind context_comparer template_token_kind sequence_splice mapping_route "
                    "expression_key collection_path json_member_key json_line_escape expression_space numeric_delimiter radix_digit identifier_byte expression_word expression_postfix "
                    "expression_length expression_parent "
                    "expression_function expression_arity defer_arguments index_argument second_argument "
                    "interpolation_escape interpolation_slot format_digit format_charge format_slot",
    "wire_rules": ("run_service_message inline_message control_message shutdown_message session_cleanup "
                   "message_delete_target session_delete_target session_description job_telemetry_field job_telemetry_type "
                   "legacy_payload label_type user_label legacy_result legacy_renewal_id poll_http_action legacy_poll_recovery log_threshold log_append "
                   "poll_retry_action poll_retry_delay_ms poll_response_resets_errors poll_session_recovery legacy_empty_poll_delay "
                   "poll_auth_challenge oauth_poll_challenge oauth_token_body refresh_body refresh_value "
                   "legacy_poll_retry broker_poll_retry "
                   "results_failure results_enabled results_order results_pair results_ack "
                   "results_status results_conclusion broker_error deprecated_access"),
    "workflow_rules": ("tool_directory_action runner_fields run_layer keep_default script_default script_label "
                       "environment_entry action_identity deferred_environment_key builtin_script_arguments boolean_text kind_matches select_node_runtime "
                       "workflow_inputs job_hook_plan webhook_format hook_shell_kind mask_hint_kind mask_source_action "
                       "command_input input_flag debug_switch "
                       "background_match control_label control_targets background_limit background_merge "
                       "background_rollup control_status"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding="utf-8")


def build_file(path):
    """Accept the project's declarative BUILD subset. Never execute Starlark."""
    rules = {}
    constants = {}
    settings = {}
    benchmark = False
    for node in ast.parse(read(path), filename=str(path)).body:
        if isinstance(node, ast.Assign):
            require(len(node.targets) == 1 and isinstance(node.targets[0], ast.Name),
                    f"{path}: expected a named constant")
            key = node.targets[0].id
            require(key not in constants, f"{path}: duplicate {key}")
            constants[key] = ast.literal_eval(node.value)
            continue
        require(isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Name), f"{path}: unexpected BUILD statement")
        call = node.value
        kind = call.func.id
        if kind == "load":
            if any("rattle_" in ast.unparse(arg) for arg in call.args[1:]):
                require(ast.literal_eval(call.args[0]) == "@rattle//bazel:rules.bzl" and not call.keywords,
                        f"{path}: expected the pinned Rattle rules")
            continue
        if kind in ("genrule", "cc_library"):
            continue
        if kind == "rattle_join":
            expected = {"name": "runner.benchmark", "crate": ":runner.crate", "image": ":runner_image",
                        "testonly": True, "tags": ["manual"]}
            attributes = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
            require("rattle_binary" in rules and not benchmark and not call.args
                    and len(call.keywords) == len(expected) and attributes == expected
                    and attributes["testonly"] is True,
                    f"{path}: only the manual test-only benchmark may join development objects")
            benchmark = True
            continue
        if kind == "config_setting":
            labels = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
            name = labels.pop("name", None)
            require(not call.args and name and name not in settings and len(labels) + 1 == len(call.keywords),
                    f"{path}: unexpected configuration")
            settings[name] = labels
            continue
        require(kind in ("rattle_binary", "rattle_library", "rattle_test") and kind not in rules,
                f"{path}: unexpected or duplicate rule {kind}")
        require(not call.args, f"{path}: unexpected positional arguments")
        values = {}
        for entry in call.keywords:
            key = entry.arg
            require(key and key not in values, f"{path}: expected explicit, unique attributes")
            if key == "crate_env":
                require(kind == "rattle_binary", f"{path}: unexpected crate environment")
                continue
            if key == "o3":
                select = entry.value
                require(kind == "rattle_binary" and isinstance(select, ast.Call)
                        and isinstance(select.func, ast.Name) and select.func.id == "select"
                        and len(select.args) == 1 and not select.keywords
                        and ast.literal_eval(select.args[0]) == {
                            ":optimizer_control": False, ":release": True, "//conditions:default": False,
                        }, f"{path}: unexpected optimizer selection")
                values[key] = True
                continue
            values[key] = (constants[entry.value.id] if isinstance(entry.value, ast.Name)
                           else ast.literal_eval(entry.value))
        require(values.get("proved") is True, f"{path}: {kind} must be proved")
        allowed = {"name", "proved", "deps", "cc_deps", "const_eval", "axioms", "crate", "size"}
        if kind == "rattle_binary":
            allowed.update(("o3", "fallback"))
            require(values.get("o3") and values.get("fallback") is False,
                    f"{path}: require full Release optimization without fallback")
        require(not values.keys() - allowed,
                f"{path}: review new Rattle rule attributes")
        rules[kind] = values
    opt = {"compilation_mode": "opt"}
    expected = {
        "release": {"values": opt},
        "optimizer_control": {"values": opt, "define_values": {"runner_optimizer": "control"}},
    } if "rattle_binary" in rules else {}
    require(settings == expected, f"{path}: unexpected optimizer configuration")
    return rules


def reviewed_imports(root):
    contracts = read(root / "foreign-contracts.txt")
    imports = re.findall(r"^axiom runner::linux::(\w+), of the symbol `\1`$", contracts, re.M)
    require(len(imports) == len(set(imports)) == 18 and contracts.count("\naxiom ") == len(imports),
            "Unexpected native contract set. Review all foreign symbols.")
    return set(imports)


FOREIGN_FN = re.compile(r"\bpub safe fn (\w+)\s*\(([^();]*)\)\s*(?:->\s*(\w+)\s*)?;")


def linux_block(source):
    # Allow leading line comments before the reviewed C block.
    # Keep the ABI literal and reject other items, including symbol remapping.
    block = re.match(r'(?:\s*//[^\n]*\n)*\s*unsafe extern "C"\s*\{([^{}]*)\}', source)
    require(block, "Expected the Linux foreign block")
    body = code_only(block[1])
    require(not FOREIGN_FN.sub("", body).strip(), "Unexpected item in the Linux foreign block")
    return body, source[block.end():]


def check_foreign(root, binary, tests):
    imports = reviewed_imports(root)
    body, _ = linux_block(read(root / "src/linux.rt"))
    declarations = [decl[1] for decl in FOREIGN_FN.finditer(body)]
    require(sorted(declarations) == sorted(imports), "Linux declarations differ from the reviewed imports")
    # Fast source check. The native build also requires recorded execution.
    referenced = set(re.findall(r"\b(runner_\w+)\s*\(", code_only(read(root / "tests/linux_test.c"))))
    require(imports <= referenced, f"Missing native tests for {sorted(imports - referenced)}")
    for target in (binary, tests):
        require(sorted(target.get("axioms", [])) == sorted("runner::linux::" + name for name in imports),
                f"{target['name']}: the native contract allowlist differs")
    require(binary.get("cc_deps") == [":linux_process"] and tests.get("cc_deps") == [],
            "Review the native dependency change")
    return len(imports)


# Skip literals (including embedded Node programs) and comments before
# looking for calls. The compiler checks the types of the resulting program.
NON_CODE = re.compile(
    r'\bb?r(?P<hash>#*)".*?"(?P=hash)|"(?:[^"\\]|\\.)*"|'
    r"'(?:[^'\\\n]|\\.)'|//[^\n]*|/\*", re.S)
COMMENT_MARK = re.compile(r"/\*|\*/")
BRACE = re.compile(r"[{}]")
TEST = re.compile(r"#\s*\[\s*test\s*\]")
TEST_HEADER = re.compile(r"\s*(?:pub\s+)?fn\s+\w+\s*\([^{};]*\)[^{};]*\{")
CALL_PATH = re.compile(r"\b\w+(?:\s*::\s*\w+)+\s*(?=\()")


def after_group(text, start, pattern, opener):
    """Start just after an opener and consume through its matching close."""
    depth = 1
    for token in pattern.finditer(text, start):
        depth += 1 if token[0] == opener else -1
        if depth == 0:
            return token.end()
    raise ValueError(f"Unclosed {opener!r} during proof inventory")


def code_only(text):
    parts = []
    at = 0
    while match := NON_CODE.search(text, at):
        parts.append(text[at:match.start()])
        at = match.end()
        if match[0] == "/*":
            at = after_group(text, at, COMMENT_MARK, "/*")
    parts.append(text[at:])
    return " ".join(parts)


def production_code(text):
    # Resolve nested bodies only after discarding braces in strings and comments.
    code = code_only(text)
    parts = []
    at = 0
    while marker := TEST.search(code, at):
        parts.append(code[at:marker.start()])
        header = TEST_HEADER.match(code, marker.end())
        require(header, "Expected a function after #[test]")
        at = after_group(code, header.end(), BRACE, "{")
    parts.append(code[at:])
    return " ".join(parts)


def runtime_calls(text):
    return {"".join(call.split()) for call in CALL_PATH.findall(production_code(text))}


def check_runtime(root):
    modules = re.findall(r"^mod (\w+);$", read(root / "src/main.rt"), re.M)
    require(len(modules) == len(set(modules)), "Duplicate runtime module")
    files = {root / "src" / f"{name}.rt" for name in modules + ["main"]}
    calls_by_module = {}
    for path in sorted(files):
        text = read(path)
        if path.name == "linux.rt":
            _, text = linux_block(text)
        # Check the trust boundary before discarding test bodies. Comments,
        # literals and embedded scripts carry no Rattle permissions.
        tokens = code_only(text)
        attributes = re.findall(r"#\s*!?\s*\[[^\]]*\]", tokens)
        dialect = "#![dialect(Rust)]"
        require(attributes.count(dialect) == int(path.name in ("main.rt", "http.rt")),
                f"{path}: review the dialect boundary")
        require(all(a in {dialect, "#[test]", "#[derive(Clone)]", "#[derive(Clone, Copy)]"} for a in attributes),
                f"{path}: review a runtime attribute change")
        require(not re.search(r"\b(?:unsafe|extern|unconfined|unproved)\b", tokens),
                f"{path}: unexpected unsafe boundary")
        # Capture the entire path. An import and a same-named method or a
        # call under another module cannot establish which library ran.
        calls_by_module[path.stem] = runtime_calls(text)
    return files, calls_by_module


def postconditions(contract):
    """Return each named guarantee separately, excluding comments and literals."""
    code = code_only(contract)
    matches = list(re.finditer(r"\bensures\s+([a-z_]\w*)\s*\{", code))
    require(len(matches) == len(re.findall(r"\bensures\b", code)),
            "Expected a name for each postcondition")
    clauses = {}
    for index, match in enumerate(matches):
        require(match[1] not in clauses, f"Repeated postcondition {match[1]}")
        end = matches[index + 1].start() if index + 1 < len(matches) else len(code)
        clauses[match[1]] = code[match.end():end]
    return clauses


@dataclass(frozen=True)
class Mutation:
    crate: str
    function: str
    clause: str
    original: str
    mutation: str
    expected: str = ""

    def apply(self, source, definitions):
        require(self.function in definitions, f"{self.crate}: unknown function {self.function}")
        contract, body = definitions[self.function]
        label = f"{self.crate}::{self.function} / {self.clause}"
        clauses = postconditions(contract)
        require(self.clause in clauses, f"{label}: unknown clause")
        require(self.original.strip() and self.original != self.mutation
                and source.count(self.original) == body.count(self.original) == 1,
                f"{label}: expected one edit in the function body")
        require(not re.search(r"\b(?:requires|ensures|unsafe|axiom|unproved)\b|#\[", self.mutation),
                f"{label}: regression must only change the implementation")
        if self.expected:
            quote = self.expected.split("⟧", 1)[0]
            require(len(quote) >= 16 and quote in clauses[self.clause],
                    f"{label}: expected diagnostic must quote the target clause")
        return source.replace(self.original, self.mutation)


def check_library(root, crate, calls_by_module):
    directory = root / crate
    rules = build_file(directory / "BUILD.bazel")
    require(set(rules) == {"rattle_library"}, f"{crate}: expected one verified library")
    rule = rules["rattle_library"]
    require(rule["name"] == crate and not rule.get("axioms") and not rule.get("cc_deps")
            and set(rule.get("deps", [])) <= {"@rattle//library/std"},
            f"{crate}: new trust or dependency edge")
    source = read(directory / "src/lib.rt")
    attributes = ["#![total]"]
    if crate == "manifest_rules":
        edit = "#[derive(Clone, Copy)]"
        for name, members in [
            ("ActionHandler", "Missing Plugin Docker Node Composite Unknown"),
            ("RunField", "Using Main Pre PreIf Post PostIf PluginKey Steps Image Entrypoint "
                         "PreEntrypoint PostEntrypoint Args Env Invalid"),
            ("StepField", "Id StepName Run Uses Shell WorkingDirectory Condition ContinueOnError StepEnv With UnknownStepField"),
            ("OutputField", "OutputDescription OutputValue UnknownOutputField"),
            ("DockerBinding", "RejectRepeated KeepSupplied InstallValue"),
            ("InputField", "DefaultTemplate LooseDefault DeprecationMessage OtherInputField"),
            ("InputNotice", "WarnDeprecated WarnUnexpected NoInputNotice"),
            ("ScalarKind", "Text NullValue Boolean DecimalInt RadixInt Floating"),
        ]:
            # Only these fieldless enums may cross branches by value.
            body = source.partition(f"{edit}\npub enum {name} {{")[2].partition("}")[0]
            require(body.replace(",", " ").split() == members.split(), f"{crate}: unexpected derive target")
            attributes.append(edit)
    if crate == "record_rules":
        edit = "#[derive(Clone, Copy)]"
        require(f"{edit}\npub enum AnnotationEdit {{ Keep, Promote, Remove }}" in source,
                f"{crate}: unexpected derive target")
        attributes.append(edit)
    if crate == "syntax_rules":
        edit = "#[derive(Clone, Copy)]"
        require(f"{edit}\npub enum ExpressionPrimary {{ GroupPrimary, CallPrimary, NamePrimary, LiteralPrimary }}"
                in source, f"{crate}: unexpected primary classification")
        attributes.append(edit)
        require(f"{edit}\npub enum ExpressionCall {{" in source, f"{crate}: unexpected derive target")
        attributes.append(edit)
    if crate == "outcome_rules":
        # These are data-only enums. Keep every other type and function on
        # the same total-only policy, even if it asks for the same derive.
        for attr, name in [("#[derive(Drop)]", "StepConclusion"), ("#[derive(Clone, Copy)]", "StatusFunction")]:
            require(f"{attr}\npub enum {name} {{" in source, f"{crate}: unexpected derive target")
            attributes.append(attr)
    require(re.findall(r"(?m)^\s*(#!?\[.*?\])", source) == attributes,
            f"{crate}: expected plain total Rattle")
    code = re.sub(r"(?m)^\s*//.*$", "", source)
    require(not re.search(r'\b(?:unsafe|unconfined|unproved|extern|requires)\b', code),
            f"{crate}: review a trust or precondition change")
    require((directory / "proofs/Lib.antt").is_file(), f"{crate}: missing proof module")
    # Keep small libraries in one source. All the total functions here have
    # a named postcondition and their body starts in column one.
    functions = re.findall(r"(?ms)^pub fn (\w+)\((.*?)^\{(.*?)^\}", source)
    definitions = {name: (contract, "{" + body + "}") for name, contract, body in functions}
    require(len(re.findall(r"(?m)^\s*(?:pub\s+)?fn\s+", source)) == len(definitions),
            f"{crate}: expected a checked definition for each function")
    require(set(REQUIRED[crate].split()) <= definitions.keys(), f"{crate}: missing baseline decision")
    callers = {}
    obligations = set()
    for name, (contract, _) in definitions.items():
        clauses = postconditions(contract)
        require(clauses, f"{crate}::{name}: missing named contract")
        obligations.update((name, clause) for clause in clauses)
        target = f"{crate}::{name}"
        callers[name] = sorted(module for module, calls in calls_by_module.items() if target in calls)
        require(callers[name], f"{crate}::{name}: no production call")
    cases = [Mutation(crate, **entry) for entry in json.loads(read(directory / "mutations.json"))]
    programs = set()
    for case in cases:
        program = case.apply(source, definitions)
        require(program not in programs,
                f"{crate}::{case.function} / {case.clause}: duplicate mutated source")
        programs.add(program)
        obligations.discard((case.function, case.clause))
    missing = [f"{crate}::{name} / {clause}" for name, clause in sorted(obligations)]
    require(not missing, f"Missing mutation targets: {missing}")
    return cases, callers


def inventory(root=ROOT, report=False):
    rules = build_file(root / "BUILD.bazel")
    require(set(rules) == {"rattle_binary", "rattle_test"}, "Check binary and test coverage")
    binary, tests = rules["rattle_binary"], rules["rattle_test"]
    require(binary["name"] == "runner" and tests["name"] == "runner_test" and tests["crate"] == ":runner",
            "The tests must compile the production crate")
    expected = {"//" + crate for crate in REQUIRED} | {"@rattle//library/std"}
    require(set(binary["deps"]) == expected, "Verify every production dependency and its regression cases")
    foreign = check_foreign(root, binary, tests)
    files, calls_by_module = check_runtime(root)
    files.update(root / name / "src/lib.rt" for name in REQUIRED)
    # The independent C# protocol model has a separate package guard and
    # Bazel targets. Never allow those models into the runtime dependency set.
    actual = {p for p in root.rglob("*.rt") if p.relative_to(root).parts[0] != "github_protocol"}
    require(actual == files, f"Unaccounted Rattle sources: {sorted(str(p.relative_to(root)) for p in actual ^ files)}")
    require((root / "proofs/Lib.antt").is_file(), "Missing runtime proof module")
    for proof in root.rglob("*.antt"):
        relative = proof.relative_to(root)
        require(relative.parts[0] in {"specs", "proofs", "github_protocol"} or
                (relative.parts[0] in REQUIRED and relative.parts[1] in {"specs", "proofs"}),
                f"{relative}: unaccounted proof source")
        require(not re.search(r"(?m)^\s*(?:pub\s+)?(?:axiom|postulate|unproved)\b", read(proof)),
                f"{relative}: unexpected logical assumption")
    cases = []
    decisions = 0
    covered = set()
    for crate in sorted(REQUIRED):
        checks, callers = check_library(root, crate, calls_by_module)
        cases.extend(checks)
        decisions += len(callers)
        for name, modules in sorted(callers.items()):
            covered.update(modules)
            if report:
                print(f"{crate}::{name} called from {', '.join(modules)}")
    missing = sorted(calls_by_module.keys() - covered)
    require(not missing, f"Runtime modules without any verified decision: {missing}")
    if report:
        print(f"Proof inventory covers {len(calls_by_module)} runtime modules, {len(REQUIRED)} total libraries, "
              f"{decisions} decisions, {len({(c.crate, c.function, c.clause) for c in cases})} named postconditions, "
              f"{len(cases)} regressions and {foreign} reviewed foreign imports.")
    return cases


if __name__ == "__main__":
    try:
        inventory(report=True)
    except (ValueError, KeyError, TypeError, OSError, SyntaxError) as error:
        sys.exit(f"Proof inventory failed. {error}")
