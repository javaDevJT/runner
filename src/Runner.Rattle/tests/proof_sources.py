"""Link production proof obligations to the pinned Linux runner source.

The C# snippets below are review anchors. Tag values and service literals are
also extracted from the original and checked against the proof statements.
Bazel checks the theorems separately. This script never executes the original.
"""
import argparse
from pathlib import Path
import re

from proof_inventory import ROOT, inventory, read, require


# Paths are relative to the original src/. Keep inferred requirements and
# platform-specific safeguards separate when reviewing a change in behavior.
RUNNER = "Runner.Listener/Runner.cs"
DISPATCH = "Runner.Listener/JobDispatcher.cs"
WORKER = "Runner.Worker/JobRunner.cs"
ACTION = "Runner.Worker/ActionRunner.cs"
CLIENT = "Sdk/RSWebApi/RunServiceHttpClient.cs"
SERVER = "Runner.Common/RunServer.cs"
JOB_ENDPOINT = "Sdk/DTWebApi/WebApi/WellKnownServiceEndpointNames.cs"
TEMPLATE = "Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TokenType.cs"
CONTEXT = "Sdk/DTPipelines/Pipelines/ContextData/PipelineContextDataType.cs"
YAML = "Sdk/DTPipelines/Pipelines/ObjectTemplating/YamlObjectReader.cs"
OPERATOR = "Sdk/DTExpressions2/Expressions2/Sdk/Operators"
LEGACY = "Runner.Listener/MessageListener.cs"
SHELL = "Runner.Worker/Handlers/ScriptHandlerHelpers.cs"

# Each entry is a production library, its decisions, and the source expressions
# from which the corresponding part of the contract was transcribed.
REFERENCE = [
    ("command_rules", "display_start display_source text_line_end", [
        (ACTION, "Action?.DisplayName", "action.DisplayNameToken != null", "FormatStepName(",
         r"TrimStart(' ', '\t', '\r', '\n')", r"IndexOfAny(new[] { '\r', '\n' })"),
    ]),
    ("command_rules", "decode_escape", [
        ("Runner.Common/ActionCommand.cs", "EscapeMapping(", '"%0D"', '"%0A"', '"%25"', '"%3A"', '"%2C"', '"%5D"', '"%3B"'),
    ]),
    ("container_rules", "volume_form", [
        ("Runner.Worker/Container/ContainerInfo.cs", 'volume.Split(":")', 'String.Equals(volumeSplit[1], "ro"'),
    ]),
    ("endpoint_rules", "system_vss_connection_name_matches select_unique_system_vss_connection", [
        (WORKER, "Endpoints.Single(", "WellKnownServiceEndpointNames.SystemVssConnection", "StringComparison.OrdinalIgnoreCase"),
        (DISPATCH, "Endpoints.SingleOrDefault("), (JOB_ENDPOINT, 'SystemVssConnection = "SystemVssConnection"'),
    ]),
    ("endpoint_rules", "oauth_access_token_is_valid", [
        ("Runner.Sdk/Util/VssUtil.cs", "Scheme == EndpointAuthorizationSchemes.OAuth", "TryGetValue(EndpointAuthorizationParameters.AccessToken"),
        ("Sdk/DTWebApi/WebApi/ServiceEndpointLegacy/EndpointAuthorization.cs", 'OAuth = "OAuth"'),
    ]),
    ("manifest_rules", "yaml_keyword yaml_numeric", [
        (YAML, "MatchNull(", "MatchBoolean(", "MatchInteger(", "MatchFloat("),
    ]),
    ("matcher_rules", "advance_action", [("Runner.Worker/IssueMatcher.cs", "if (pattern.Loop)", "isFirst || !isLast")]),
    ("policy", "retry_session_with_primary", [
        ("Runner.Listener/BrokerMessageListener.cs", "HostContext.AllowAuthMigration", "ex is not TaskAgentSessionConflictException"),
    ]),
    ("policy", "unhandled_exit", [("Runner.Worker/StepsRunner.cs", "ApplyContinueOnError(step.ContinueOnError)")]),
    ("service_rules", "acquisition_target", [
        (RUNNER, "string.IsNullOrEmpty(messageRef.RunServiceUrl)", "LoadCredentials(allowAuthUrlV2: false)",
         "new Uri(settings.ServerUrl)", "LoadCredentials(allowAuthUrlV2: true)", "new Uri(messageRef.RunServiceUrl)"),
        ("Sdk/DTWebApi/WebApi/ActionsRunServerHttpClient.cs", 'new HttpMethod("GET")',
         "25adab70-1379-4186-be8e-b643061ebe3a", "messageId = messageId", "new ApiResourceVersion(6.0, 1)"),
    ]),
    ("service_rules", "request_target directory_length", [
        (RUNNER, "new Uri(messageRef.RunServiceUrl), credsV2"),
        (DISPATCH, "VssUtil.GetVssCredential(systemConnection)", "ConnectAsync(systemConnection.Url, jobServerCredential)"),
        (WORKER, "VssUtil.GetVssCredential(systemConnection)", "ConnectAsync(systemConnection.Url, jobServerCredential)"),
        (CLIENT, "new Uri(requestUri,", 'new HttpMethod("POST")'),
    ]),
    ("service_rules", "response_accepted", [
        (CLIENT, "SendAsync<AgentJobRequestMessage>", "SendAsync<RenewJobResponse>", "await Send2Async("),
        (DISPATCH, "renewResponse.LockedUntil", "firstJobRequestRenewed.TrySetResult(0)"),
    ]),
    ("service_rules", "terminal_error retry_request retry_operation", [
        (CLIENT, 'error?.Source == "actions-run-service"', "switch ((HttpStatusCode)error.Code)"),
        ("Sdk/RSWebApi/Contracts/RunServiceError.cs", 'Name = "statusCode"'),
        (SERVER, "ex is not TaskOrchestrationJobAlreadyAcquiredException", "ex is not VssUnauthorizedException"),
        ("Runner.Common/RunnerService.cs", "int maxAttempts = 5", "attempt < maxAttempts"),
        (DISPATCH, "int firstRenewRetryLimit = 5", "firstRenewRetryLimit-- > 0"),
        (WORKER, "completeJobRetryLimit = 5", "completeJobRetryLimit-- > 0"),
    ]),
    ("service_rules", "initial_dispatch renewal_due", [
        (DISPATCH, "Task.WhenAny(firstJobRequestRenewed.Task", "if (renewJobRequest.IsCompleted)",
         "jobRequestCancellationToken.IsCancellationRequested", "firstJobRequestRenewed.TrySetResult(0)",
         "HostContext.Delay(TimeSpan.FromSeconds(60), token)"),
    ]),
    ("syntax_rules", "context_token_kind template_token_kind", [(CONTEXT, "CaseSensitiveDictionary"), (TEMPLATE, "BasicExpression")]),
    ("syntax_rules", "should_evaluate_right", [(f"{OPERATOR}/And.cs", "if (result.IsFalsy)"),
                                              (f"{OPERATOR}/Or.cs", "if (result.IsTruthy)")]),
    ("wire_rules", "legacy_payload", [(LEGACY, "_session.EncryptionKey.Value.Length == 0", "message.IV.Length == 0")]),
    ("workflow_rules", "environment_entry", [("Runner.Worker/FileCommandManager.cs", '"NODE_OPTIONS"')]),
    ("workflow_rules", "builtin_script_arguments", [
        (SHELL, '["bash"] = "--noprofile --norc -e -o pipefail {0}"', '["sh"] = "-e {0}"', '["python"] = "{0}"'),
        ("Runner.Worker/Handlers/ScriptHandler.cs", 'GetScriptArgumentsFormat("sh")'),
    ]),
    ("workflow_rules", "hook_shell_kind", [("Runner.Common/HostContext.cs", "GetDefaultShellForScript(")]),
]

# The following are implementation-level guarantees. For example the C# SDK
# uses a JSON library and its own HTTP stack, while this runner checks bytes.
LOCAL = {
    "archive_rules": "member_kind_allowed is_parent_component size_within_limit",
    "boundary": "c_text environment_name config_octet endpoint_text push_argument valid_port decimal_id flag_word",
    "command_rules": "lf_line_end mask_range_valid extend_coverage",
    "container_rules": "valid_host_path valid_environment_name absolute_script_path",
    "manifest_rules": "mapping_offset",
    "policy": "http_status successful transient timeout_seconds can_start may_terminate",
    "record_rules": "guid hex_field text_field",
    "stream_rules": "complete_prefix node_argv",
    "syntax_rules": "hex_digit hex_quad surrogate_pair depth_exceeded",
    "wire_rules": "poll_http_action legacy_poll_recovery log_chunk_length",
    "workflow_rules": "kind_matches select_node_runtime",
}


def check_coverage(cases):
    listed = [(lib, name) for lib, names, _ in REFERENCE for name in names.split()]
    listed.extend((lib, name) for lib, names in LOCAL.items() for name in names.split())
    eligible = {(case.crate, case.function) for case in cases}
    require(len(set(listed)) == len(listed), "Duplicate proof source classification")
    require(eligible == set(listed), f"Review proof sources for {sorted(eligible ^ set(listed))}")


def check_tags(original, path, name, expected, rules):
    constants = dict(re.findall(r"const Int32 (\w+) = (\d+);", original))
    require(constants.keys() == expected.keys(), f"{path}: review the set of wire tags")
    contract = rules.split(f"pub fn {name}(", 1)[1].split("\n{", 1)[0]
    for field, kind in expected.items():
        clause = f"tag ≡ {constants[field]} → result ≡ types.TOKEN_{kind}"
        require(clause in contract, f"{name}: missing proof of C# {field} tag {constants[field]}")


def bytes_literal(text):
    return "[ " + ", ".join(map(str, text.encode("ascii"))) + " ]"


def verify(root, upstream):
    sources = {}
    for lib, names, anchors in REFERENCE:
        for path, *expressions in anchors:
            if path not in sources:
                sources[path] = read(upstream / "src" / path)
            for expression in expressions:
                require(expression in sources[path], f"{lib} {names}: review {path}, missing {expression!r}")
    rules = read(root / "syntax_rules/src/lib.rt")
    check_tags(sources[CONTEXT], CONTEXT, "context_token_kind", {
        "String": "STRING", "Array": "ARRAY", "Dictionary": "OBJECT", "Boolean": "BOOLEAN",
        "Number": "NUMBER", "CaseSensitiveDictionary": "OBJECT",
    }, rules)
    check_tags(sources[TEMPLATE], TEMPLATE, "template_token_kind", {
        "String": "STRING", "Sequence": "ARRAY", "Mapping": "OBJECT", "BasicExpression": "EXPRESSION",
        "InsertExpression": "UNSUPPORTED", "Boolean": "BOOLEAN", "Number": "NUMBER", "Null": "NULL",
    }, rules)
    contract = read(root / "service_rules/specs/Lib.antt")
    methods = re.findall(r"public async Task[^\n]*? (GetJobMessage|RenewJob|CompleteJob)Async\(.*?"
                         r'new HttpMethod\("(\w+)"\).*?new Uri\(requestUri, "(\w+)"\)', sources[CLIENT], re.S)
    operations = {"GetJobMessage": "acquire", "RenewJob": "renew", "CompleteJob": "complete"}
    require(len(methods) == 3 and {m[0] for m in methods} == operations.keys(), "Review the Run Service operations")
    for method, verb, route in methods:
        require(verb == "POST" and f"{operations[method]} = {bytes_literal(route)}" in contract,
                f"{method}: review method and route in service_rules")
    require(bytes_literal("actions-run-service") in contract, "Missing Run Service error provenance")
    require(bytes_literal("SystemVssConnection") in read(root / "endpoint_rules/src/lib.rt"),
            "Missing SystemVssConnection proof")
    print(f"Verified production references in {len(sources)} original C# files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-root", type=Path, required=True)
    args = parser.parse_args()
    check_coverage(inventory())
    verify(ROOT, args.upstream_root)


if __name__ == "__main__":
    main()
