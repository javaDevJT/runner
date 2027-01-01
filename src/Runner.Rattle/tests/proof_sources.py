"""Link production proof obligations to the pinned Linux runner source.

The C# snippets below are review anchors. Tag values and service literals are
also extracted from the original and checked against the proof statements.
Bazel checks the theorems separately. This script never executes the original.
"""
import argparse
import json
from pathlib import Path
import re

from proof_inventory import ROOT, inventory, read, require


# Paths are relative to the original src/. Keep inferred requirements and
# platform-specific safeguards separate when reviewing a change in behavior.
RUNNER = "Runner.Listener/Runner.cs"
DISPATCH = "Runner.Listener/JobDispatcher.cs"
WORKER = "Runner.Worker/JobRunner.cs"
ACTION = "Runner.Worker/ActionRunner.cs"
BACKGROUND = "Runner.Worker/BackgroundStepCoordinator.cs"
PIPELINE_DIRECTORY = "Runner.Worker/PipelineDirectoryManager.cs"
JOB_EXTENSION = "Runner.Worker/JobExtension.cs"
ACTION_MANAGER = "Runner.Worker/ActionManager.cs"
MANIFEST = "Runner.Worker/ActionManifestManager.cs"
LEGACY_MANIFEST = "Runner.Worker/ActionManifestManagerLegacy.cs"
EXECUTION = "Runner.Worker/ExecutionContext.cs"
SETTINGS = "Runner.Common/ConfigurationStore.cs"
URL_UTIL = "Runner.Sdk/Util/UrlUtil.cs"
CLIENT = "Sdk/RSWebApi/RunServiceHttpClient.cs"
SERVER = "Runner.Common/RunServer.cs"
JOB_ENDPOINT = "Sdk/DTWebApi/WebApi/WellKnownServiceEndpointNames.cs"
TEMPLATE = "Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TokenType.cs"
CONVERTER = "Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs"
TEMPLATE_EVALUATOR = "Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateEvaluator.cs"
CONTEXT = "Sdk/DTPipelines/Pipelines/ContextData/PipelineContextDataType.cs"
YAML = "Sdk/DTPipelines/Pipelines/ObjectTemplating/YamlObjectReader.cs"
EXPRESSIONS = "Sdk/DTExpressions2/Expressions2"
LEXER = f"{EXPRESSIONS}/Tokens/LexicalAnalyzer.cs"
EXPRESSION_UTILITY = f"{EXPRESSIONS}/Sdk/ExpressionUtility.cs"
OPERATOR = f"{EXPRESSIONS}/Sdk/Operators"
EXPRESSION_FUNCTIONS = f"{EXPRESSIONS}/Sdk/Functions"
STEP_EXECUTORS = ("Runner.Worker/StepsRunner.cs", "Runner.Worker/Handlers/CompositeActionHandler.cs")
LEGACY = "Runner.Listener/MessageListener.cs"
BROKER_LISTENER = "Runner.Listener/BrokerMessageListener.cs"
AGENT_MESSAGES = "Sdk/DTWebApi/WebApi"
TASK_RESULT = f"{AGENT_MESSAGES}/TaskResult.cs"
AGENT_CLIENT = f"{AGENT_MESSAGES}/TaskAgentHttpClient.cs"
AGENT_CLIENT_BASE = "Sdk/DTGenerated/Generated/TaskAgentHttpClientBase.cs"
VSS_FORMATTER = "Sdk/WebApi/WebApi/VssJsonMediaTypeFormatter.cs"
RESULTS_CLIENT = "Sdk/WebApi/WebApi/ResultsHttpClient.cs"
RESULTS_CONTRACTS = "Sdk/WebApi/WebApi/Contracts.cs"
BROKER_CLIENT = "Sdk/WebApi/WebApi/BrokerHttpClient.cs"
RAW_CLIENT = "Sdk/WebApi/WebApi/RawHttpClientBase.cs"
BROKER_KINDS = "Sdk/RSWebApi/Contracts/BrokerErrorKind.cs"
SHUTDOWN = "Sdk/DTPipelines/Pipelines/RunnerShutdownMessage.cs"
SHELL = "Runner.Worker/Handlers/ScriptHandlerHelpers.cs"
NODE_HANDLER = "Runner.Worker/Handlers/NodeScriptActionHandler.cs"
CONTAINER_HANDLER = "Runner.Worker/Handlers/ContainerActionHandler.cs"

HOOK_ORDER = [
    (JOB_EXTENSION, "await actionManager.PrepareActionsAsync(context, message.Steps);",
     "if (!string.IsNullOrEmpty(startedHookPath))", "new JobHookData(ActionRunStage.Pre, startedHookPath)",
     "preJobSteps.AddRange(prepareResult.ContainerSetupSteps);",
     'message.Variables.TryGetValue("system.workflowFileFullPath", out VariableValue workflowFileFullPath)',
     'message.ContextData.TryGetValue("inputs", out var pipelineContextData)',
     'var inputs = pipelineContextData.AssertDictionary("inputs");', "if (!string.IsNullOrEmpty(completedHookPath))",
     "new JobHookData(ActionRunStage.Post, completedHookPath)", "steps.AddRange(preJobSteps);", "steps.AddRange(jobSteps);"),
    (WORKER, "jobSteps = await jobExtension.InitializeJob(jobContext, message);",
     "return await CompleteJobAsync(server, jobContext, message, TaskResult.Canceled);",
     "return await CompleteJobAsync(server, jobContext, message, TaskResult.Failed);",
     "jobContext.JobSteps.Enqueue(step);"),
    ("Runner.Worker/JobHookProvider.cs", "if (!File.Exists(hookData.Path))",
     "executionContext.WriteWebhookPayload();", "fileCommandManager.InitializeFiles(executionContext, null);",
     "await handler.RunAsync(hookData.Stage);"),
    (EXECUTION, "Directory.CreateDirectory(workflowDirectory);", 'var gitHubEvent = GetGitHubContext("event");',
     "if (gitHubEvent != null)", "File.WriteAllText(workflowFile, gitHubEvent, new UTF8Encoding(false));",
     'SetGitHubContext("event_path", workflowFile);'),
]

# Each entry is a production library, its decisions, and the source expressions
# from which the corresponding part of the contract was transcribed.
REFERENCE = [
    ("archive_rules", "batch_resolution", [
        (ACTION_MANAGER, "GetBoolean(Constants.Runner.Features.BatchActionResolution)",
         'StringUtil.ConvertToBoolean(Environment.GetEnvironmentVariable("ACTIONS_BATCH_ACTION_RESOLUTION"))'),
        ("Runner.Common/Constants.cs", 'BatchActionResolution = "actions_batch_action_resolution";'),
        ("Runner.Sdk/Util/StringUtil.cs", "switch (value.ToLowerInvariant())", 'case "1":',
         'case "true":', 'case "$true":'),
        ("Runner.Worker/Variables.cs", "bool.TryParse(Get(name), out val)"),
    ]),
    ("archive_rules", "resolve_key resolve_group", [
        (ACTION_MANAGER, "if (repositoryActions.Count > 0)", "if (actionsToResolve.Count > 0)",
         "await GetDownloadInfoAsync(executionContext, repositoryActions)",
         ".GroupBy(x => GetDownloadInfoLookupKey(x))", "var action = x.First();",
         "StringComparer.Ordinal", "!resolvedDownloadInfos.ContainsKey(lookupKey) && pendingKeys.Add(lookupKey)",
         'return $"{repositoryReference.Name}@{repositoryReference.Ref}";',
         "if (actionReferences.Count == 0)", "Pipelines.PipelineConstants.SelfAlias"),
    ]),
    ("archive_rules", "launch_error", [
        ("Runner.Common/Constants.cs", 'DisplayHelpfulActionsDownloadErrors = "actions_display_helpful_actions_download_errors";'),
        ("Runner.Common/LaunchServer.cs", "if (!displayHelpfulActionsDownloadErrors)",
         "_launchClient.GetResolveActionsDownloadInfoAsync(", "_launchClient.GetResolveActionsDownloadInfoAsyncV2("),
        ("Sdk/WebApi/WebApi/LaunchHttpClient.cs", "HttpStatusCode.UnprocessableEntity",
         "ReadJsonContentAsync<ActionDownloadResolutionErrorCollection>", "errors.Errors.Select(kvp => kvp.Value.Message)",
         "throw new UnresolvableActionDownloadInfoException(", "HttpStatusCode.TooManyRequests",
         "throw new NonRetryableActionDownloadInfoException("),
    ]),
    ("archive_rules", "preparation_category", [
        (JOB_EXTENSION, "actionManager.PrepareActionsAsync(context, message.Steps)"),
        (ACTION_MANAGER, "catch (FailedToResolveActionDownloadInfoException ex)",
         'executionContext.InfrastructureError(ex.InnerException?.Message ?? ex.Message, category: "resolve_action");',
         "catch (FailedToDownloadActionException ex)",
         'executionContext.InfrastructureError(ex.InnerException?.Message ?? ex.Message, category: "error_download_action");',
         "catch (InvalidActionArchiveException ex)",
         'executionContext.InfrastructureError(ex.Message, category: "invalid_action_download");'),
    ]),
    ("archive_rules", "resolution_failure transfer_failure action_operation action_result", [
        (ACTION_MANAGER, 'Operation = "resolve_actions"', 'Operation = "download_action"',
         'resolveFailure == null ? "succeeded" : resolveFailure.GetType().Name',
         'downloadFailure == null ? "succeeded" : downloadFailure.GetType().Name',
         "if (ex is WebApi.UnresolvableActionDownloadInfoException)",
         "throw new WebApi.FailedToResolveActionDownloadInfoException(",
         "ArgUtil.NotNull(actionDownloadInfos.Actions", "throw new InvalidActionArchiveException(",
         "throw new InvalidOperationException(", "throw new AccessDeniedException(",
         "catch (OperationCanceledException) when (executionContext.CancellationToken.IsCancellationRequested)",
         "catch (Exception ex) when (!(ex is AccessDeniedException) && !(ex is OperationCanceledException)",
         "throw new FailedToDownloadActionException("),
    ]),
    ("archive_rules", "extraction_failure", [
        (ACTION_MANAGER, "if (exitCode != 0)", "throw new InvalidActionArchiveException(",
         "new DirectoryInfo(stagingDirectory).GetDirectories()", "if (subDirectories.Length != 1)",
         "throw new InvalidOperationException($\"'{archiveFile}' contains '{subDirectories.Length}' directories\")"),
    ]),
    ("archive_rules", "archive_auth", [
        (EXECUTION, 'Global.Variables.Get("system.github.token")', 'githubContext["token"] = githubAccessToken',
         'githubContext[pair.Key] = pair.Value'),
        (ACTION_MANAGER, 'var defaultAccessToken = executionContext.GetGitHubContext("token")',
         'HostContext.SecretMasker.AddValue(actionDownloadInfo.Authentication?.Token)',
         'string.IsNullOrEmpty(actionDownloadInfo.Authentication?.Token)', 'Token = defaultAccessToken',
         'Variables.GetBoolean(Constants.Runner.Features.UseBearerTokenForCodeload) == true',
         'Host.StartsWith("codeload.", StringComparison.OrdinalIgnoreCase)',
         'PathAndQuery.StartsWith("/_codeload/", StringComparison.OrdinalIgnoreCase)',
         'new AuthenticationHeaderValue("Bearer", token)', 'x-access-token:{token}',
         'HostContext.SecretMasker.AddValue(base64EncodingToken)', 'new AuthenticationHeaderValue("Basic", base64EncodingToken)'),
        ("Runner.Worker/Variables.cs", "bool.TryParse(Get(name), out val)"),
    ]),
    ("archive_rules", "retry_action", [
        (ACTION_MANAGER, 'for (var attempt = 1; attempt <= 3; attempt++)',
         'attempt < 3 && !(ex is WebApi.UnresolvableActionDownloadInfoException) && !(ex is WebApi.NonRetryableActionDownloadInfoException)',
         'while (retryCount < 3)', 'retryCount > 0', 'HttpHeaders.IsRetry, "1"',
         'HttpStatusCode.NotFound', 'HttpStatusCode.Forbidden', 'catch (ActionNotFoundException)',
         'catch (AccessDeniedException)', 'catch (Exception ex) when (retryCount < 2)',
         'when (executionContext.CancellationToken.IsCancellationRequested)'),
        ("Sdk/WebApi/WebApi/LaunchHttpClient.cs", "HttpStatusCode.UnprocessableEntity",
         "throw new UnresolvableActionDownloadInfoException", "HttpStatusCode.TooManyRequests",
         "throw new NonRetryableActionDownloadInfoException"),
        ("Sdk/Common/Common/Utility/HttpHeaders.cs", 'IsRetry = "X-Is-Retry"'),
    ]),
    ("archive_rules", "action_delay", [
        (ACTION_MANAGER, 'Environment.GetEnvironmentVariable("_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF")',
         'GetRandomBackoff(TimeSpan.FromSeconds(10), TimeSpan.FromSeconds(30))', 'int timeoutSeconds = 20 * 60',
         'HttpStatusCode.TooManyRequests', 'UrlUtil.GetRetryAfter(response.Headers)',
         'ConvertRetryAfterToTimeSpan(retryAfterHeader, TimeSpan.FromSeconds(10), TimeSpan.FromMinutes(10))'),
        (URL_UTIL, 'headers.TryGetValues("retry-after", out var headerValues)', "headerValues.FirstOrDefault()"),
        ("Sdk/Common/Common/VssNetworkHelper.cs", 'retryAfterValue.Date.Value - DateTimeOffset.UtcNow',
         'if (delta > TimeSpan.Zero)', 'retryAfterDelay?.TotalSeconds < minBackoff.TotalSeconds',
         'minBackoff.Add(TimeSpan.FromSeconds(30))', 'retryAfterDelay?.TotalSeconds > maxBackoff.TotalSeconds',
         'maxBackoff.Add(TimeSpan.FromSeconds(30))', 'return retryAfterDelay'),
    ]),
    ("child_rules", "cleanup_enabled", [
        ("Runner.Worker/JobExtension.cs", 'jobContext.Global.Variables.GetBoolean("process.clean") ?? true;'),
        ("Runner.Worker/Variables.cs", "public bool? GetBoolean(string name)", "if (bool.TryParse(Get(name), out val))"),
    ]),
    ("child_rules", "tracking_match", [
        ("Runner.Common/Constants.cs", 'ProcessTrackingId = "RUNNER_TRACKING_ID";'),
        ("Runner.Common/ProcessExtensions.cs", "Dictionary<string, string> env = new();",
         "envContent.Split('\\0', StringSplitOptions.RemoveEmptyEntries)", "envStr.Split('=', 2)",
         "env[keyValuePair[0]] = keyValuePair[1];", "env.TryGetValue(variable, out string envVariable)"),
        ("Runner.Worker/JobExtension.cs", "proc.Value.GetEnvironmentVariable(HostContext, Constants.ProcessTrackingId)",
         "string.Equals(lookupId, _processLookupId, StringComparison.OrdinalIgnoreCase)"),
    ]),
    ("child_rules", "signal_window", [
        ("Runner.Sdk/ProcessInvoker.cs", "TimeSpan.FromMilliseconds(7500)", "TimeSpan.FromMilliseconds(2500)",
         "if (!killProcessOnCancel)", "await SendSIGINT(_sigintTimeout)", "await SendSIGTERM(_sigtermTimeout)",
         "int errorCode = kill(_proc.Id, (int)signal);", "Task.WhenAny(Task.Delay(timeout), _processExitedCompletionSource.Task)"),
        ("Runner.Worker/Handlers/ScriptHandler.cs", "killProcessOnCancel: false"),
        ("Runner.Worker/Handlers/NodeScriptActionHandler.cs", "killProcessOnCancel: false"),
        ("Runner.Listener/JobDispatcher.cs", "workerDispatcher.Cancel(jobCancelMessage.Timeout)",
         "killProcessOnCancel: true", "if (timeout.TotalSeconds < 60)", "timeout = TimeSpan.FromSeconds(60);",
         "WorkerCancelTimeoutKillTokenSource.CancelAfter(timeout.Subtract(TimeSpan.FromSeconds(15)));"),
        ("Sdk/DTWebApi/WebApi/JobCancelMessage.cs", "public Guid JobId", "public TimeSpan Timeout"),
    ]),
    ("child_rules", "path_source path_join", [
        ("Runner.Worker/Handlers/Handler.cs", "ExecutionContext.Global.PrependPath.Count == 0",
         "containerStepHost.PrependPath = prepend", "RuntimeVariables.Get(Constants.PathVariable) ??",
         "taskEnvPATH ??", "System.Environment.GetEnvironmentVariable(Constants.PathVariable) ??",
         "PathUtil.PrependPath(prepend, originalPath)"),
        ("Runner.Worker/Variables.cs", "StringComparer.OrdinalIgnoreCase", "Value = value ?? string.Empty;"),
        ("Runner.Sdk/Util/WhichUtil.cs", "Environment.GetEnvironmentVariable(PathUtil.PathVariable)",
         "PathUtil.PrependPath(prependPath, path)"),
        ("Runner.Sdk/Util/PathUtil.cs", "if (string.IsNullOrEmpty(currentPath))",
         "currentPath.StartsWith(path + Path.PathSeparator, IOUtil.FilePathStringComparison)",
         "return path + Path.PathSeparator + currentPath;"),
        ("Runner.Sdk/Util/IOUtil.cs", "StringComparison FilePathStringComparison", "return StringComparison.Ordinal;"),
        ("Runner.Worker/Handlers/StepHost.cs", 'if (!string.IsNullOrEmpty(PrependPath))',
         '$"{PrependPath}:{Container.ContainerRuntimePath}" : PrependPath'),
        ("Runner.Worker/Container/DockerUtil.cs", 'string.Equals(keyValue[0], "PATH")', "return keyValue[1];"),
    ]),
    ("child_rules", "has_service_runtime has_optional_service_url has_cache_mode runtime_url", [
        (source, 'Environment["ACTIONS_RUNTIME_URL"] = systemConnection.Url.AbsoluteUri',
         'Environment["ACTIONS_RUNTIME_TOKEN"] = systemConnection.Authorization.Parameters',
         '!string.IsNullOrEmpty(cacheUrl)', '!string.IsNullOrEmpty(resultsUrl)', '!string.IsNullOrEmpty(cacheMode)',
         '!string.IsNullOrEmpty(pipelinesServiceUrl)', 'Environment["ACTIONS_RUNTIME_URL"] = pipelinesServiceUrl')
        for source in (NODE_HANDLER, CONTAINER_HANDLER)
    ]),
    ("child_rules", "has_oidc_pair", [
        (source, 'TryGetValue("GenerateIdTokenUrl",', '!string.IsNullOrEmpty(generateIdTokenUrl)',
         'Environment["ACTIONS_ID_TOKEN_REQUEST_URL"] = generateIdTokenUrl',
         'Environment["ACTIONS_ID_TOKEN_REQUEST_TOKEN"] = systemConnection.Authorization.Parameters')
        for source in (NODE_HANDLER, CONTAINER_HANDLER, "Runner.Worker/Handlers/ScriptHandler.cs")
    ]),
    ("child_rules", "has_cache_service_v2", [
        (NODE_HANDLER, 'GetBoolean("actions_uses_cache_service_v2") ?? false',
         'Environment["ACTIONS_CACHE_SERVICE_V2"] = bool.TrueString'),
    ]),
    ("backoff_rules", "factory_retry factory_timeout", [
        ("Runner.Sdk/Util/VssUtil.cs", 'Environment.GetEnvironmentVariable("GITHUB_ACTIONS_RUNNER_HTTP_RETRY")',
         'Environment.GetEnvironmentVariable("GITHUB_ACTIONS_RUNNER_HTTP_TIMEOUT")', "maxRetryRequest = 3;",
         "Math.Min(Math.Max(maxRetryRequest, 3), 10)", "timeout ?? TimeSpan.FromSeconds(100)",
         "Math.Min(Math.Max(httpRequestTimeoutSeconds, 100), 1200)", "GetHttpRequestSettings(timeout)"),
        ("Runner.Common/RunnerServer.cs", "TimeSpan.FromSeconds(100)", "TimeSpan.FromSeconds(60)"),
        ("Runner.Common/BrokerServer.cs", "VssUtil.CreateRawConnection(serverUri, credentials)"),
        (SERVER, "VssUtil.CreateRawConnection(serverUri, credentials)"),
        *[(f"Runner.Common/{client}Server.cs", "VssUtil.GetHttpRequestSettings(null)",
           "new VssHttpRetryMessageHandler(settings.MaxRetryRequest)") for client in ("Launch", "Results")],
        *[(f"Sdk/WebApi/WebApi/{client}Connection.cs", "new VssHttpRetryMessageHandler(this.Settings.MaxRetryRequest)")
          for client in ("Vss", "Raw")],
    ]),
    ("backoff_rules", "sdk_retry_limit oauth_retryable", [
        ("Sdk/WebApi/WebApi/OAuth/VssOAuthTokenHttpClient.cs", "var retryOptions = new VssHttpRetryOptions();",
         "retryOptions.RetryableStatusCodes.Add(HttpStatusCode.InternalServerError);",
         "new VssHttpRetryMessageHandler(retryOptions, messageHandler)"),
        ("Sdk/Common/Common/VssHttpRetryOptions.cs", "this.MaxRetries = 5;", "this.RetryableStatusCodes ="),
    ]),
    ("backoff_rules", "retryable_status retryable_curl", [
        ("Sdk/Common/Common/VssHttpRetryOptions.cs", "HttpStatusCode.BadGateway", "HttpStatusCode.GatewayTimeout",
         "HttpStatusCode.ServiceUnavailable", "HttpStatusCode.TooManyRequests",
         "response.Headers.Contains(HttpHeaders.VssHostOfflineError)", "if (filter(response))"),
        ("Sdk/Common/Common/Utility/HttpHeaders.cs", 'VssHostOfflineError = "X-VSS-HostOfflineError"'),
        ("Sdk/Common/Common/VssNetworkHelper.cs", 'ex.GetType().Name == "CurlException"', "ex.HResult < 94"),
        ("Sdk/Common/Common/VssCommonConstants.cs", "enum CurlErrorCode"),
    ]),
    ("backoff_rules", "sdk_resend sdk_delay", [
        ("Sdk/Common/Common/VssHttpRetryMessageHandler.cs", "maxAttempts = retryOptions.MaxRetries + 1",
         "attempt < maxAttempts && canRetry", 'request.Headers.Add(HttpHeaders.IsRetry, "1")',
         "catch (TimeoutException)", "GetExponentialBackoff(attempt, minBackoff",
         "ConvertRetryAfterToTimeSpan(retryAfterHeader, minBackoff"),
        ("Sdk/Common/Common/Utility/HttpHeaders.cs", 'IsRetry = "X-Is-Retry"'),
        ("Sdk/Common/Common/VssHttpRetryOptions.cs", "s_minBackoff = TimeSpan.FromSeconds(10)",
         "s_maxBackoff = TimeSpan.FromMinutes(10)", "s_backoffCoefficient = TimeSpan.FromSeconds(1)"),
        ("Sdk/Common/Common/Utility/BackoffTimerHelper.cs", "deltaBackoff.TotalMilliseconds * 0.8",
         "deltaBackoff.TotalMilliseconds * 1.2", "(Math.Pow(2.0, (Double)attempt) - 1.0) * randomBackoff"),
    ]),
    ("backoff_rules", "request_delay", [
        ("Runner.Common/RunnerService.cs", "GetRandomBackoff(TimeSpan.FromSeconds(5), TimeSpan.FromSeconds(15))"),
        (DISPATCH, "GetRandomBackoff(TimeSpan.FromSeconds(1), TimeSpan.FromSeconds(10))"),
        (WORKER, "await Task.Delay(TimeSpan.FromSeconds(5))"),
        ("Sdk/Common/Common/Utility/BackoffTimerHelper.cs", "random.Next((Int32)minBackoff.TotalMilliseconds"),
    ]),
    ("backoff_rules", "acquisition_count acquisition_delay", [
        (RUNNER, "_acquireJobThrottler.Reset()", "_acquireJobThrottler.IncrementAndWaitAsync("),
        ("Runner.Listener/ErrorThrottler.cs", "++_count <= 1", "attempt: _count - 2",
         "MinBackoff = TimeSpan.FromSeconds(1)", "MaxBackoff = TimeSpan.FromMinutes(1)"),
        ("Sdk/Common/Common/Utility/BackoffTimerHelper.cs", "deltaBackoff.TotalMilliseconds * 0.8",
         "deltaBackoff.TotalMilliseconds * 1.2", "(Math.Pow(2.0, (Double)attempt) - 1.0) * randomBackoff"),
    ]),
    ("workflow_rules", "debug_switch", [
        ("Runner.Worker/Worker.cs", "SecretVariableMaskWhitelist = new(StringComparer.OrdinalIgnoreCase)",
         "Constants.Variables.Actions.StepDebug", "Constants.Variables.Actions.RunnerDebug"),
        ("Runner.Common/Constants.cs", 'StepDebug = "ACTIONS_STEP_DEBUG";', 'RunnerDebug = "ACTIONS_RUNNER_DEBUG";'),
    ]),
    ("command_rules", "command_route", [
        ("Runner.Common/ActionCommand.cs", "registeredCommands.Contains(commandName)", "new ActionCommand(commandName)"),
        ("Runner.Common/ExtensionManager.cs", 'case "GitHub.Runner.Worker.IActionCommandExtension":'),
        ("Runner.Worker/ActionCommandManager.cs", 'private const string _stopCommand = "stop-commands";',
         '_registeredCommands = new(StringComparer.OrdinalIgnoreCase);', 'commandExt.Command != "internal-set-repo-path"',
         '!ActionCommandManager.EnhancedAnnotationsEnabled(context) && actionCommand.Command == "notice"',
         'string.Equals(actionCommand.Command, _stopToken, StringComparison.OrdinalIgnoreCase)',
         'ValidateStopToken(context, actionCommand.Data);', '_registeredCommands.Remove(_stopToken);'),
    ]),
    ("command_rules", "command_echo", [
        (EXECUTION, "EchoOnActionCommand = Global.Variables.Step_Debug ?? false;",
         r'message?.Replace("\r\n", "\n")?.Split("\n");', "context.Write(WellKnownTags.Debug, line);"),
        ("Runner.Worker/ActionCommandManager.cs", "if (context.EchoOnActionCommand && !extension.OmitEcho)",
         'context.Output($"::{Command}::***");', "context.EchoOnActionCommand = true;",
         "context.EchoOnActionCommand = false;", "context.Output(input);"),
    ]),
    ("command_rules", "output_command", [
        ("Runner.Worker/ActionCommandManager.cs",
         "if (!context.Global.HasDeprecatedSetOutput)", "if (!context.Global.HasDeprecatedSaveState)",
         'Message = "DeprecatedCommand: set-output"', 'Message = "DeprecatedCommand: save-state"',
         "string.IsNullOrEmpty(outputName)", "string.IsNullOrEmpty(stateName)"),
        (WORKER, "MaskTelemetrySecrets(jobContext.Global.JobTelemetry)"),
    ]),
    ("command_rules", "variable_mask", [
        ("Runner.Worker/Worker.cs", "variable.Value.IsSecret && !SecretVariableMaskWhitelist.Contains(variable.Key)",
         "variable.Value.Value?.Trim() ?? string.Empty", "HostContext.SecretMasker.AddValue(value)",
         "StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries"),
        ("Sdk/DTLogging/Logging/SecretMasker.cs", "if (String.IsNullOrEmpty(value))",
         "String encodedValue = valueEncoder(value);"),
        ("Runner.Common/HostContext.cs", "ValueEncoders.Base64StringEscape", "ValueEncoders.UriDataEscape"),
    ]),
    ("command_rules", "mask_registration", [
        ("Sdk/DTLogging/Logging/SecretMasker.cs", "if (String.IsNullOrEmpty(value))",
         "if (m_originalValueSecrets.Contains(valueSecrets[0]))",
         "String encodedValue = valueEncoder(value);", "if (!String.IsNullOrEmpty(encodedValue))",
         "m_originalValueSecrets.Add(valueSecrets[0]);", "m_valueSecrets.Add(valueSecret);"),
        ("Sdk/DTLogging/Logging/ValueSecret.cs", "String.Equals(m_value, item.m_value, StringComparison.Ordinal)"),
    ]),
    ("command_rules", "mask_fragment", [
        ("Runner.Common/HostContext.cs", "ValueEncoders.TrimDoubleQuotes",
         "ValueEncoders.PowerShellPreAmpersandEscape", "ValueEncoders.PowerShellPostAmpersandEscape"),
        ("Sdk/DTLogging/Logging/ValueEncoders.cs", "value.Length > 8", "secretSection.Length >= 6",
         'value.IndexOf("&+") + "&+".Length + 1', 'value.LastIndexOf("&") + "&".Length'),
    ]),
    ("command_rules", "starts_mask extend_coverage", [
        ("Sdk/DTLogging/Logging/RegexSecret.cs", "while (startIndex < input.Length)",
         "startIndex = match.Index + 1;", "yield return new ReplacementPosition(match.Index, match.Length);"),
        ("Sdk/DTLogging/Logging/SecretMasker.cs", "if (String.IsNullOrEmpty(input))",
         "secretPositions.OrderBy(x => x.Start)", "if (secretPosition.Start <= currentReplacement.End)",
         "Math.Max(currentReplacement.End, secretPosition.End)", 'stringBuilder.Append("***");'),
    ]),
    ("command_rules", "step_summary_action", [
        ("Runner.Worker/FileCommandManager.cs", "public const int AttachmentSizeLimit = 1024 * 1024;",
         "if (String.IsNullOrEmpty(filePath) || !File.Exists(filePath))", "if (fileSize == 0)",
         "if (fileSize > AttachmentSizeLimit)", "context.Error(String.Format(Constants.Runner.UnsupportedSummarySize,",
         "while ((line = streamReader.ReadLine()) != null)", "var maskedLine = HostContext.SecretMasker.MaskSecrets(line);",
         "streamWriter.WriteLine(maskedLine);"),
        ("Runner.Common/Constants.cs", 'UnsupportedSummarySize = "$GITHUB_STEP_SUMMARY upload aborted,'),
    ]),
    ("command_rules", "marker_escape", [
        ("Runner.Worker/Handlers/CompositeActionHandler.cs", "return ActionCommand.EscapeValue(value);",
         "EscapeProperty(markerId)", "EscapeProperty(SanitizeDisplayName(step.DisplayName))"),
        ("Runner.Common/ActionCommand.cs", "public static string EscapeValue(string value)",
         "for (int i = _escapeMappings.Length - 1; i >= 0; i--)", '"%25"', '"%5D"', '"%0A"', '"%0D"', '"%3B"'),
    ]),
    ("command_rules", "context_unit", [
        (CONVERTER, 'nameBuilder.AppendSegment($"__{name}");'),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/ReferenceNameBuilder.cs",
         "c >= 'a' && c <= 'z'", "c >= 'A' && c <= 'Z'", "c >= '0' && c <= '9'", "c == '_'", "c == '-'",
         'm_name.Append("_");', "m_name.Append(c);", "attempt < 1000", "m_distinctNames.Add(candidate)"),
        ("Sdk/DTPipelines/Pipelines/PipelineConstants.cs", "MaxNodeNameLength = 100;"),
    ]),
    ("stream_rules", "utf16_prefix", [
        (EXECUTION, "private const int _maxIssueMessageLength = 4096;",
         "issue.Message = HostContext.SecretMasker.MaskSecrets(issue.Message);",
         "issue.Message = issue.Message[.._maxIssueMessageLength];"),
        ("Runner.Worker/Handlers/CompositeActionHandler.cs", "SanitizeDisplayName(step.DisplayName)",
         "internal const int MaxDisplayNameLength = 1000;", "result.Substring(0, MaxDisplayNameLength)"),
        ("Runner.Common/JobServerQueue.cs", "line.Substring(0, 1024)"),
    ]),
    ("command_rules", "display_start display_source text_line_end", [
        (ACTION, "Action?.DisplayName", "action.DisplayNameToken != null", "FormatStepName(",
         r"TrimStart(' ', '\t', '\r', '\n')", r"IndexOfAny(new[] { '\r', '\n' })"),
    ]),
    ("command_rules", "property_format property_start", [
        ("Runner.Common/ActionCommand.cs", "cmdInfo.Substring(spaceIndex + 1).Trim();",
         "cmdInfo.Substring(spaceIndex + 1);", "propertiesStr.Split(new[] { ',' }",
         "propertiesStr.Split(new[] { ';' }", "StringComparer.OrdinalIgnoreCase",
         "propertyStr.Split(new[] { '=' }, count: 2, options: StringSplitOptions.RemoveEmptyEntries)",
         "command.Properties[pair[0]] = UnescapeProperty(pair[1]);",
         "command.Properties[pair[0]] = Unescape(pair[1]);"),
    ]),
    ("command_rules", "decode_escape", [
        ("Runner.Common/ActionCommand.cs", "EscapeMapping(", '"%0D"', '"%0A"', '"%25"', '"%3A"', '"%2C"', '"%5D"', '"%3B"'),
    ]),
    ("container_rules", "job_dictionary", [
        (EXECUTION, "var jobContext = new JobContext();", 'jobDictionary.AssertDictionary("job")',
         "jobContext[pair.Key] = pair.Value;", 'ExpressionValues["job"] = jobContext;'),
        ("Runner.Worker/JobContext.cs", 'this.TryGetValue("services", out var services)',
         "services is DictionaryContextData servicesDictionary", "return servicesDictionary;",
         'this["services"] = new DictionaryContextData();', 'this.TryGetValue("container", out var container)',
         "container is DictionaryContextData containerDictionary", "return containerDictionary;",
         'this["container"] = new DictionaryContextData();'),
        (WORKER, "jobContext.InitializeJob(message, jobRequestCancellationToken);",
         "jobSteps = await jobExtension.InitializeJob(jobContext, message);", "await stepsRunner.RunAsync(jobContext);"),
        (STEP_EXECUTORS[0], "jobContext.JobContext.Status = (jobContext.Result ?? TaskResult.Succeeded).ToActionResult();"),
    ]),
    ("container_rules", "job_fields", [
        ("Runner.Worker/ContainerOperationProvider.cs",
         'executionContext.JobContext.Container["network"] = new StringContextData(containerNetwork);',
         'executionContext.JobContext.Container["id"] = new StringContextData(container.ContainerId);',
         'executionContext.JobContext.Services[container.ContainerNetworkAlias] = service;'),
        ("Runner.Worker/Container/ContainerHooks/ContainerHookManager.cs",
         "if (containerId != null)", 'context.JobContext.Container["id"] = new StringContextData(containerId);',
         "if (containerNetwork != null)", 'context.JobContext.Container["network"] = new StringContextData(containerNetwork);',
         "context.JobContext.Services[globalContainerInfo.ContainerNetworkAlias] = service;"),
    ]),
    ("container_rules", "template_paths", [
        ("Runner.Common/Constants.cs", 'UseContainerPathForTemplate = "DistributedTask.UseContainerPathForTemplate";'),
        (JOB_EXTENSION, "GetBoolean(Constants.Runner.Features.UseContainerPathForTemplate) ?? false",
         'context.SetGitHubContext("host-workspace", githubWorkspace);',
         'context.SetGitHubContext("workspace", githubWorkspace);'),
        (ACTION, "if (ExecutionContext.Global.Container != null)", "stepHost = containerStepHost;",
         "GetBoolean(Constants.Runner.Features.UseContainerPathForTemplate) ?? false",
         "inputs = EvaluateStepInputs(stepHost);", "ExecutionContext.GetExpressionValues(stepHost);",
         "templateEvaluator.EvaluateStepInputs(Action.Inputs, expressionValues, ExecutionContext.ExpressionFunctions)"),
        (EXECUTION, "if (stepHost is ContainerStepHost)"),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConstants.cs",
         'HostWorkspace = "host-workspace";'),
        ("Runner.Worker/Expressions/HashFilesFunction.cs",
         "if (!githubContext.TryGetValue(PipelineTemplateConstants.HostWorkspace, out var workspace))",
         "githubContext.TryGetValue(PipelineTemplateConstants.Workspace, out workspace);"),
    ]),
    ("container_rules", "template_member", [
        (EXECUTION, "if (key == PipelineTemplateConstants.HostWorkspace)", "if (dict[key] is StringContextData)",
         "if (!string.IsNullOrEmpty(value))", "new StringContextData(stepHost.ResolvePathForStepHost(context, value))",
         "else if (dict[key] is DictionaryContextData)", "else if (dict[key] is CaseSensitiveDictionaryContextData)"),
        ("Sdk/DTPipelines/Pipelines/ContextData/PipelineContextDataExtensions.cs",
         "if (value is DictionaryContextData dictionary)", "nameof(DictionaryContextData)"),
        ("Runner.Worker/Handlers/StepHost.cs", r"""path = path.Trim('\"');""",
         "path.StartsWith(x.SourceVolumePath)", "return Container.TranslateToContainerPath(path);"),
    ]),
    ("container_rules", "job_mount", [
        ("Runner.Worker/Container/ContainerInfo.cs", "foreach (var mapping in _pathMappings)",
         "if (string.Equals(path, mapping.ContainerPath))",
         "path.StartsWith(mapping.ContainerPath + Path.DirectorySeparatorChar)",
         "return mapping.HostPath + path.Remove(0, mapping.ContainerPath.Length);",
         "_pathMappings.Insert(0, new PathMapping(hostCommonPath, containerCommonPath));"),
        ("Runner.Worker/ContainerOperationProvider.cs",
         "container.TranslateToContainerPath(HostContext.GetDirectory(WellKnownDirectory.Temp))",
         "container.TranslateToContainerPath(HostContext.GetDirectory(WellKnownDirectory.Tools))",
         'container.ContainerEnvironmentVariables["HOME"] = container.TranslateToContainerPath(tempHomeDirectory);'),
        ("Runner.Worker/Handlers/StepHost.cs",
         "environment[envKey] = this.Container.TranslateToContainerPath(environment[envKey]);"),
    ]),
    ("container_rules", "action_path_match action_mount", [
        ("Runner.Worker/Container/ContainerInfo.cs", "if (string.Equals(path, mapping.HostPath))",
         "path.StartsWith(mapping.HostPath + Path.DirectorySeparatorChar)",
         "return mapping.ContainerPath + path.Remove(0, mapping.HostPath.Length);",
         "_pathMappings.Insert(0, new PathMapping(hostCommonPath, containerCommonPath));"),
        ("Runner.Worker/Handlers/ContainerActionHandler.cs",
         'container.AddPathTranslateMapping(tempDirectory, "/github/runner_temp");',
         'container.AddPathTranslateMapping(tempHomeDirectory, "/github/home");',
         'container.AddPathTranslateMapping(tempWorkflowDirectory, "/github/workflow");',
         'container.AddPathTranslateMapping(tempFileCommandDirectory, "/github/file_commands");',
         'container.AddPathTranslateMapping(defaultWorkingDirectory, "/github/workspace");',
         "container.ContainerEnvironmentVariables[variable.Key] = container.TranslateToContainerPath(variable.Value);"),
    ]),
    ("container_rules", "docker_cgroup_tail", [
        ("Runner.Worker/ContainerOperationProvider.cs", 'File.ReadLines("/proc/1/cgroup")',
         'x.IndexOf(":/docker/", StringComparison.OrdinalIgnoreCase) >= 0'),
    ]),
    ("container_rules", "docker_digit docker_api", [
        ("Runner.Worker/Container/DockerCommandManager.cs",
         "string serverVersionStr = (await ExecuteDockerCommandAsync(", "{{.Server.APIVersion}}",
         'ArgUtil.NotNullOrEmpty(serverVersionStr, "Docker.Server.Version");',
         "string clientVersionStr = (await ExecuteDockerCommandAsync(", "{{.Client.APIVersion}}",
         'ArgUtil.NotNullOrEmpty(serverVersionStr, "Docker.Client.Version");',
         r'Regex verRegex = new("\\d+\\.\\d+(\\.\\d+)?", RegexOptions.IgnoreCase);',
         "var serverVersionMatchResult = verRegex.Match(serverVersionStr);",
         "Version.TryParse(serverVersionMatchResult.Value, out serverVersion)",
         "var clientVersionMatchResult = verRegex.Match(serverVersionStr);",
         "Version.TryParse(clientVersionMatchResult.Value, out clientVersion)",
         "if (!string.IsNullOrEmpty(message.Data))", "output.Add(message.Data);", "requireExitCodeZero: true"),
        ("Runner.Worker/ContainerOperationProvider.cs", "Version requiredDockerEngineAPIVersion = new(1, 35);",
         "if (dockerVersion.ServerVersion < requiredDockerEngineAPIVersion)",
         "if (dockerVersion.ClientVersion < requiredDockerEngineAPIVersion)"),
    ]),
    ("container_rules", "volume_form", [
        ("Runner.Worker/Container/ContainerInfo.cs", 'volume.Split(":")', 'String.Equals(volumeSplit[1], "ro"'),
    ]),
    ("container_rules", "hook_reply hook_save", [
        ("Runner.Worker/Container/ContainerHooks/ContainerHookManager.cs",
         "jobContainer.IsAlpine = response.IsAlpine.Value;", "SaveHookState(context, response.State, input);",
         "if (hookState == null)", "context.Global.ContainerHookState = hookState;",
         "Command = HookCommand.CleanupJob,", "            await ExecuteHookScript<HookResponse>(context, input, ActionRunStage.Pre, prependPath);"),
        ("Runner.Worker/Container/ContainerHooks/HookResponse.cs",
         "public JObject State", "public bool? IsAlpine", "if (hasJobContainer && IsAlpine == null)"),
    ]),
    ("container_rules", "hook_container hook_service", [
        ("Runner.Worker/Container/ContainerHooks/ContainerHookManager.cs",
         "var containerId = response.Context.Container?.Id;", "jobContainer.ContainerId = containerId;",
         "jobContainer.ContainerNetwork = containerNetwork;", "response.Context.Services[i];", "serviceContainers[i];",
         "globalContainerInfo.AddPortMappings(responseContainerInfo.Ports);",
         "context.JobContext.Services[globalContainerInfo.ContainerNetworkAlias] = service;"),
        ("Runner.Worker/Container/ContainerHooks/HookResponse.cs",
         "IList<ResponseContainer> Services { get; set; } = new List<ResponseContainer>();",
         "IDictionary<string, string> Ports { get; set; }"),
        ("Runner.Worker/Container/ContainerInfo.cs", "AddPortMappings(IDictionary<string, string> portMappings)",
         "foreach (var pair in portMappings)"),
    ]),
    ("file_rules", "finish_status", [
        ("Runner.Worker/FileCommandManager.cs", "foreach (var fileCommand in _commandExtensions)",
         "fileCommand.ProcessCommand(context,", "context.CommandResult = TaskResult.Failed;",
         "foreach (var pair in pairs)", "yield return new KeyValuePair<string, string>"),
    ]),
    ("endpoint_rules", "results_target", [
        ("Runner.Common/JobServerQueue.cs", 'jobRequest.Variables.TryGetValue("system.github.results_endpoint",',
         'serviceEndPoint.Authorization.Parameters.TryGetValue("AccessToken",', "!string.IsNullOrEmpty(accessToken)",
         "!string.IsNullOrEmpty(resultsReceiverEndpoint)"),
    ]),
    ("endpoint_rules", "system_vss_connection_name_matches select_unique_system_vss_connection", [
        (WORKER, "Endpoints.Single(", "WellKnownServiceEndpointNames.SystemVssConnection", "StringComparison.OrdinalIgnoreCase"),
        (DISPATCH, "Endpoints.SingleOrDefault("), (JOB_ENDPOINT, 'SystemVssConnection = "SystemVssConnection"'),
    ]),
    ("endpoint_rules", "oauth_access_token_is_valid", [
        ("Runner.Sdk/Util/VssUtil.cs", "Scheme == EndpointAuthorizationSchemes.OAuth", "TryGetValue(EndpointAuthorizationParameters.AccessToken"),
        ("Sdk/DTWebApi/WebApi/ServiceEndpointLegacy/EndpointAuthorization.cs", 'OAuth = "OAuth"'),
    ]),
    ("exception_rules", "terminal_completion", [
        (WORKER, "await jobServer.RaisePlanEventAsync(", "return TaskResult.Failed;"),
        (DISPATCH, "await runnerServer.FinishAgentRequestAsync(", "completeJobRequestRetryLimit-- > 0"),
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "if (IsJsonResponse(response))",
         "response.StatusCode == HttpStatusCode.ProxyAuthenticationRequired"),
        ("Sdk/DTWebApi/WebApi/Exceptions.cs", "class InvalidLicenseHubException"),
    ]),
    ("service_rules", "completion_delay", [
        (WORKER, "completeJobRetryLimit = 5", "await Task.Delay(TimeSpan.FromSeconds(5));",
         "catch (VssUnauthorizedException ex)", "catch (TaskOrchestrationJobNotFoundException ex)"),
        (DISPATCH, "completeJobRequestRetryLimit = 5", "await Task.Delay(TimeSpan.FromSeconds(5));"),
    ]),
    ("exception_rules", "resolve_type canonical_type_key", [
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "protected virtual IDictionary<String, Type> TranslatedExceptions",
         "return wrappedException.Unwrap(this.TranslatedExceptions);"),
        ("Sdk/WebApi/WebApi/WrappedException.cs", "typeMapping.TryGetValue(TypeKey, out type)",
         "baseTranslatedExceptions.TryGetValue(TypeKey, out type)",
         '{ "VssAccessCheckException", typeof(Security.AccessCheckException) }',
         "exception = UnWrap(innerException);", "if (exception is VssException)",
         "((VssException)exception).ErrorCode = this.ErrorCode;", "exception = new VssServiceException(Message, innerException);",
         "m_type = LoadType(TypeName);", "Type.GetType(typeName, false, true);", "LookupExceptionAttributeMapping(typeName)",
         'm_typeName = m_typeName.Substring(0, m_typeName.IndexOf(",")) + ", Sdk";'),
        ("Sdk/Common/Common/VssException.cs", "typeKey = exceptionType.Name;", "typeName = exceptionAttribute.TypeName;",
         'typeName = exceptionType.FullName + ", " + asmName.Name;'),
        ("Sdk/DTWebApi/WebApi/Exceptions.cs", "class AccessDeniedException", "class TaskAgentNotFoundException",
         "class TaskAgentPoolNotFoundException", "class TaskAgentSessionExpiredException", "class TaskAgentAccessTokenExpiredException"),
        ("Sdk/WebApi/WebApi/Exceptions/RunnerNotFoundException.cs", "class RunnerNotFoundException"),
        ("Sdk/WebApi/WebApi/Exceptions/HostedRunnerDeprovisionedException.cs", "class HostedRunnerDeprovisionedException"),
        ("Sdk/Common/Common/Exceptions/AuthenticationExceptions.cs", "class VssUnauthorizedException"),
    ]),
    ("exception_rules", "vss_response_type", [
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "if (exToThrow == null || !(exToThrow is VssException))",
         "exToThrow = new VssServiceResponseException(response.StatusCode, message, exToThrow);", "throw exToThrow;"),
        ("Sdk/WebApi/WebApi/VssServiceResponseException.cs", "class VssServiceResponseException : VssServiceException"),
        ("Sdk/Common/Common/Exceptions/CommonExceptions.cs", "class VssServiceException : VssException"),
        ("Sdk/Common/Common/Exceptions/AuthenticationExceptions.cs", "class VssUnauthorizedException : VssException"),
        ("Sdk/WebApi/WebApi/Exceptions/RunnerNotFoundException.cs", "class RunnerNotFoundException : Exception"),
        ("Sdk/WebApi/WebApi/Exceptions/HostedRunnerDeprovisionedException.cs", "class HostedRunnerDeprovisionedException : Exception"),
        ("Sdk/WebApi/WebApi/Exceptions/SecurityExceptions.cs", "class SecurityException : VssServiceException",
         "class AccessCheckException : SecurityException"),
        ("Sdk/DTWebApi/WebApi/Exceptions.cs", "class DistributedTaskException : VssServiceException",
         "class SecurityException : DistributedTaskException", "class AccessDeniedException : SecurityException",
         "class TaskAgentNotFoundException : DistributedTaskException", "class TaskAgentPoolNotFoundException : DistributedTaskException",
         "class TaskAgentSessionExpiredException : DistributedTaskException", "class TaskAgentAccessTokenExpiredException : DistributedTaskException",
         "class UnresolvableActionDownloadInfoException : DistributedTaskException", "class NonRetryableActionDownloadInfoException : DistributedTaskException"),
    ]),
    ("exception_rules", "session_expired", [
        (LEGACY, "ex is TaskAgentSessionExpiredException &&", "ex is TaskAgentNotFoundException"),
    ]),
    ("exception_rules", "terminal_action_download_error", [
        ("Runner.Worker/ActionManager.cs", "!(ex is WebApi.UnresolvableActionDownloadInfoException)",
         "!(ex is WebApi.NonRetryableActionDownloadInfoException)"),
        ("Sdk/DTWebApi/WebApi/Exceptions.cs", "class UnresolvableActionDownloadInfoException",
         "class NonRetryableActionDownloadInfoException"),
    ]),
    ("hosted_rules", "github_fields", [
        (EXECUTION, 'new StringContextData(Global.Variables.Get("system.github.token"))',
         'Global.Variables.Get("system.github.job")', 'githubContext["token"] = githubAccessToken;',
         'if (!string.IsNullOrEmpty(githubJob))', 'githubContext["job"] = new StringContextData(githubJob);',
         'ExpressionValues["github"].AssertDictionary("github")', 'githubContext[pair.Key] = pair.Value;'),
    ]),
    ("hosted_rules", "enterprise_urls enterprise_port", [
        (EXECUTION, "if (githubContext.TryGetValue(name, out var value))", "if (value is StringContextData)",
         'value.ToJToken()'),
        (JOB_EXTENSION, 'string.IsNullOrEmpty(context.GetGitHubContext("server_url")) && !runnerSettings.IsHostedServer && !string.IsNullOrEmpty(runnerSettings.GitHubUrl)',
         "var url = new Uri(runnerSettings.GitHubUrl);",
         'var portInfo = url.IsDefaultPort ? string.Empty : $":{url.Port.ToString(CultureInfo.InvariantCulture)}";',
         'context.SetGitHubContext("server_url", $"{url.Scheme}://{url.Host}{portInfo}");',
         'context.SetGitHubContext("api_url", $"{url.Scheme}://{url.Host}{portInfo}/api/v3");',
         'context.SetGitHubContext("graphql_url", $"{url.Scheme}://{url.Host}{portInfo}/api/graphql");'),
    ]),
    ("hosted_rules", "github_host", [
        (URL_UTIL, "bool IsHostedServer(UriBuilder gitHubUrl)", "GITHUB_ACTIONS_RUNNER_FORCE_GHES"),
    ]),
    ("hosted_rules", "pipelines_host broker_host resolve_hosted", [
        (SETTINGS, "if (_isHostedServer.HasValue)", "UrlUtil.IsHostedServer(new UriBuilder(GitHubUrl))",
         "GITHUB_ACTIONS_RUNNER_FORCE_EMPTY_GITHUB_URL_IS_HOSTED", "GITHUB_ACTIONS_RUNNER_FORCE_GHES",
         "var serverUrl = new UriBuilder(ServerUrl)", "var serverUrlV2 = new UriBuilder(ServerUrlV2)"),
    ]),
    ("identity_rules", "pool_hint pool_match", [
        ("Runner.Listener/Configuration/ConfigurationManager.cs",
         "TaskAgentPool defaultPool = agentPools?.Where(x => x.IsInternal).FirstOrDefault();",
         "agentPools?.Where(x => !x.IsHosted).Count() > 0", "poolName = command.GetRunnerGroupName(defaultPool?.Name);",
         "string.Equals(poolName, x.Name, StringComparison.OrdinalIgnoreCase) && !x.IsHosted).FirstOrDefault();",
         "agentPool = defaultPool;"),
        ("Runner.Listener/CommandSettings.cs", 'defaultValue: defaultPoolName ?? "default",'),
        ("Sdk/DTWebApi/WebApi/RunnerGroup.cs", '[JsonProperty("is_hosted")]', '[JsonProperty("default")]',
         "IsHosted = x.IsHosted,", "IsInternal = x.IsDefault"),
    ]),
    ("identity_rules", "agent_write", [
        ("Runner.Listener/Configuration/ConfigurationManager.cs",
         "runnerSettings.AgentName = command.GetRunnerName();",
         "GetRunnerByNameAsync(runnerSettings.GitHubUrl, registerToken, runnerSettings.AgentName);",
         "GetAgentsAsync(runnerSettings.AgentName);", "agent = agents.FirstOrDefault();",
         "if (command.GetReplace())", "agent = UpdateExistingAgent(agent, publicKey,",
         "throw new TaskAgentExistsException(", "agent = CreateNewAgent(runnerSettings.AgentName,",
         "runnerSettings.AgentId = agent.Id;"),
        ("Runner.Common/RunnerDotcomServer.cs", "/runners?name={Uri.EscapeDataString(agentName)}"),
        ("Sdk/DTWebApi/WebApi/ListRunnersResponse.cs", "Id = runner.Id, Name = runner.Name"),
    ]),
    ("identity_rules", "renewal_name", [
        ("Runner.Listener/JobDispatcher.cs", "if (!firstJobRequestRenewed.Task.IsCompleted)",
         "firstJobRequestRenewed.TrySetResult(0);", "UpdateAgentNameIfNeeded(request.ReservedAgent?.Name);",
         "private void UpdateAgentNameIfNeeded(string agentName)",
         "!string.Equals(_runnerSettings.AgentName, agentName, StringComparison.Ordinal);",
         "if (!isNewAgentName || string.IsNullOrEmpty(agentName))", "_runnerSettings.AgentName = agentName;",
         "_configurationStore.SaveSettings(_runnerSettings);", 'Trace.Error("Cannot update the settings file:");'),
        ("Sdk/DTWebApi/WebApi/TaskAgentJobRequest.cs", "public TaskAgentReference ReservedAgent"),
    ]),
    ("identity_rules", "valid_pool_id", [
        ("Runner.Common/ConfigurationStore.cs", "public ulong AgentId", "public int PoolId"),
        ("Sdk/DTWebApi/WebApi/TaskAgentPoolReference.cs", "public Int32 Id"),
    ]),
    ("identity_rules", "environment_update", [
        ("Runner.Listener/Program.cs", "var separatorIndex = env.IndexOf('=')", "if (separatorIndex > 0)",
         "string envValue = null", "if (env.Length > separatorIndex + 1)",
         "Environment.SetEnvironmentVariable(envKey, envValue)"),
    ]),
    ("identity_rules", "migrated_oauth", [
        ("Runner.Listener/Configuration/CredentialManager.cs", "store.GetCredentials()", "store.GetMigratedCredentials()",
         "migratedCred.Scheme == Constants.Configuration.OAuth", "credData = migratedCred;", "GetCredentialProvider(credData.Scheme)"),
    ]),
    ("identity_rules", "enable_auth_migration", [
        (RUNNER, "var cred = store.GetCredentials();", "cred.Scheme == Constants.Configuration.OAuth",
         'cred.Data.ContainsKey("EnableAuthMigrationByDefault")', 'HostContext.EnableAuthMigration("EnableAuthMigrationByDefault")'),
    ]),
    ("identity_rules", "broker_fallback", [
        (RUNNER, "configManager.LoadMigratedSettings()", "_listener is BrokerMessageListener && migratedSettings.IsHostedServer",
         "allowMessageListenerFallback = false;", "usedMigratedSettings = true;", "if (!usedMigratedSettings)"),
    ]),
    ("identity_rules", "broker_failure", [
        ("Sdk/Common/Common/RawHttpMessageHandler.cs", "responseWrapper.StatusCode == HttpStatusCode.Unauthorized",
         "new VssUnauthorizedException(message)", "throw unauthorizedException"),
        (BROKER_CLIENT, "result.StatusCode == HttpStatusCode.Forbidden", "throw new AccessDeniedException(result.Error)",
         "result.StatusCode == HttpStatusCode.Conflict", "throw new TaskAgentSessionConflictException(result.Error)"),
        (BROKER_LISTENER, "ex is AccessDeniedException", "ex is VssUnauthorizedException",
         "ex is TaskAgentSessionConflictException"),
    ]),
    ("identity_rules", "broker_exception", [
        (BROKER_LISTENER, "if (!HostContext.AllowAuthMigration &&", 'string.Equals(vssOAuthEx.Error, "invalid_client", StringComparison.OrdinalIgnoreCase)',
         "!IsSessionCreationExceptionRetriable(ex)", "ex is TaskAgentSessionConflictException",
         "HostContext.DeferAuthMigration(TimeSpan.FromMinutes(60)"),
        ("Sdk/WebApi/WebApi/OAuth/VssOAuthTokenProvider.cs", "!String.IsNullOrEmpty(tokenResponse.AccessToken)",
         "!String.IsNullOrEmpty(tokenResponse.Error)", "Error = tokenResponse.Error"),
    ]),
    ("identity_rules", "retry_migrated_session", [
        (BROKER_CLIENT, "result.StatusCode == HttpStatusCode.Conflict", "throw new TaskAgentSessionConflictException(result.Error)"),
        (BROKER_LISTENER, "_maxMigratedSettingsRetries = 3", "ex is not TaskAgentSessionConflictException",
         "_migratedSettingsRetryCount >= _maxMigratedSettingsRetries", "_sessionCreationRetryInterval = TimeSpan.FromSeconds(30)",
         "_sessionConflictRetryLimit = TimeSpan.FromMinutes(4)", "* _sessionCreationRetryInterval.TotalSeconds >= _sessionConflictRetryLimit.TotalSeconds"),
    ]),
    ("identity_rules", "registration_fips", [
        ("Runner.Listener/Configuration/ConfigurationManager.cs",
         'agent.Properties.GetValue("RequireFipsCryptography", true).ToString()', "runner.RunnerAuthorization.LegacyAuthorizationUrl"),
        ("Sdk/WebApi/WebApi/Contracts/PropertiesCollection.cs", "if (!TryGetValue<T>(key, out value))", "value = defaultValue;"),
    ]),
    ("identity_rules", "enabled_flag", [
        ("Runner.Common/JobServerQueue.cs", "StringUtil.ConvertToBoolean(resultsUseSdkVariable?.Value)"),
        ("Runner.Worker/CreateArtifactsFileCommand.cs", "StringUtil.ConvertToBoolean(Environment.GetEnvironmentVariable(EnableEnvVar))"),
        ("Runner.Listener/Configuration/OAuthCredential.cs", 'GetValueOrDefault("requireFipsCryptography"), false)'),
        ("Runner.Sdk/Util/StringUtil.cs", "switch (value.ToLowerInvariant())", 'case "1":', 'case "true":',
         'case "$true":', "return defaultValue;"),
    ]),
    ("identity_rules", "assertion_mode", [
        ("Sdk/WebApi/WebApi/VssSigningCredentials.cs", "if (requireFipsCryptography)", "RSASignaturePadding.Pss",
         "RSASignaturePadding.Pkcs1", "return JWTAlgorithm.PS256;", "return JWTAlgorithm.RS256;",
         "rsa.SignData(input, HashAlgorithmName.SHA256, m_signaturePadding)"),
    ]),
    ("manifest_rules", "uses_kind uses_external", [
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs",
         'uses.Value.StartsWith("docker://", StringComparison.Ordinal)',
         r'uses.Value.StartsWith("./") || uses.Value.StartsWith(".\\")',
         "PipelineConstants.TryParseSelfRepository(uses.Value", "uses.Value.Split('@')",
         r"Split(new[] { '/', '\\' }, StringSplitOptions.RemoveEmptyEntries)",
         "usesSegments.Length != 2", "pathSegments.Length < 2", "String.IsNullOrEmpty(gitRef)",
         'String.Join("/", pathSegments.Skip(2))'),
        ("Sdk/DTPipelines/Pipelines/PipelineConstants.cs", 'SelfRepositoryPrefix = "$/"',
         "usesValue.Substring(SelfRepositoryPrefix.Length).TrimStart('/')", "path.Contains('@')"),
    ]),
    ("manifest_rules", "self_source", [
        ("Sdk/DTPipelines/Pipelines/PipelineConstants.cs", 'SelfRepositoryAlias = "selfRepository"'),
        ("Runner.Common/Constants.cs", 'SelfRepository = "actions_self_repository"'),
        ("Runner.Worker/ExecutionContext.cs", 'ExpressionValues.TryGetValue("job", out var jobDictionary)',
         "jobContext[pair.Key] = pair.Value;"),
        ("Runner.Worker/JobContext.cs", 'TryGetValue("workflow_repository"', 'TryGetValue("workflow_sha"'),
        (ACTION_MANAGER, "GetBoolean(Constants.Runner.Features.SelfRepository) == true",
         "repoAction.Name ?? executionContext.JobContext?.WorkflowRepository",
         "repoAction.Ref ?? executionContext.JobContext?.WorkflowSha",
         "string.IsNullOrEmpty(repoName) || string.IsNullOrEmpty(repoRef)",
         "repoAction.Name = repoName;", "repoAction.Ref = repoRef;"),
    ]),
    ("manifest_rules", "action_file", [
        ("Runner.Common/Constants.cs", 'ActionManifestYmlFile = "action.yml";', 'ActionManifestYamlFile = "action.yaml";'),
        ("Runner.Worker/ActionManager.cs", "Path.Combine(actionDirectory, Constants.Path.ActionManifestYmlFile);",
         "Path.Combine(actionDirectory, Constants.Path.ActionManifestYamlFile);",
         'Path.Combine(actionDirectory, "Dockerfile");', 'Path.Combine(actionDirectory, "dockerfile");',
         "if (File.Exists(manifestFile) || File.Exists(manifestFileYaml))", "if (File.Exists(manifestFile))",
         "definition.Data = manifestManager.Load(executionContext, manifestFile);",
         "definition.Data = manifestManager.Load(executionContext, manifestFileYaml);",
         "else if (File.Exists(dockerFile))", "Image = dockerFile", "else if (File.Exists(dockerFileLowerCase))",
         "Image = dockerFileLowerCase"),
    ]),
    ("manifest_rules", "yaml_keyword yaml_numeric", [
        (YAML, "MatchNull(", "MatchBoolean(", "MatchInteger(", "MatchFloat("),
    ]),
    ("manifest_rules", "yaml_word yaml_float_word yaml_radix_digit", [
        (YAML, 'case "Null":', 'case "TRUE":', 'case "False":', 'case ".NaN":', 'case "-.Inf":',
         'case "+.INF":', "Int32.TryParse(str.Substring(2), NumberStyles.AllowHexSpecifier",
         "Convert.ToInt32(str.Substring(2), 8)"),
    ]),
    ("manifest_rules", "yaml_scientific", [
        *[(f"{root}/ExpressionConstants.cs", 'String NumberFormat = "G15";')
          for root in (EXPRESSIONS, "Sdk/Expressions")],
        *[(f"{root}/EvaluationResult.cs", "((Double)Value).ToString(ExpressionConstants.NumberFormat, CultureInfo.InvariantCulture)")
          for root in (EXPRESSIONS, "Sdk/Expressions")],
        (f"{EXPRESSION_FUNCTIONS}/ToJson.cs", "str = value.ConvertToString();"),
        ("Sdk/Expressions/Sdk/Functions/ToJson.cs", "str = value.ConvertToString();"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TemplateToken.cs",
         "result.Kind == ValueKind.Null ? String.Empty : result.ConvertToString();"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/Tokens/NumberToken.cs",
         'm_value.ToString("G15", CultureInfo.InvariantCulture)'),
        ("Sdk/DTObjectTemplating/ObjectTemplating/TemplateReader.cs",
         "nextKeyScalar.Column, nextKeyScalar.ToString()", "literal.Column, literal.ToString()"),
    ]),
    ("manifest_rules", "yaml_tag_matches", [
        (YAML, 'c_stringTag = "tag:yaml.org,2002:string"', "scalar.Style != ScalarStyle.Plain",
         "case c_booleanTag:", "case c_floatTag:", "case c_integerTag:", "case c_nullTag:"),
    ]),
    ("manifest_rules", "input_source", [
        ("Runner.Worker/ActionRunner.cs", "foreach (KeyValuePair<string, string> input in inputs)",
         "foreach (var input in definition.Data.Inputs)", "if (!inputs.ContainsKey(key))",
         "inputs[key] = manifestManager.EvaluateDefaultInput(ExecutionContext, key, input.Value)"),
        (MANIFEST, "actionDefinition.Inputs.Add(inputName, metadata.Value)",
         "actionDefinition.Inputs.Add(inputName, new StringToken(null, null, null, string.Empty))"),
        ("Runner.Worker/Handlers/Handler.cs", "foreach (KeyValuePair<string, string> pair in Inputs)",
         "pair.Key?.Replace(' ', '_').ToUpperInvariant()"),
    ]),
    ("manifest_rules", "input_field input_context", [
        *((path, 'string.Equals(metadataName, "default", StringComparison.OrdinalIgnoreCase)',
           'string.Equals(metadataName, "deprecationMessage", StringComparison.OrdinalIgnoreCase)',
           'metadata.Value.AssertString("input deprecationMessage")',
           'actionDefinition.Deprecated = new Dictionary<String, String>()') for path in (MANIFEST, LEGACY_MANIFEST)),
        (MANIFEST, 'TemplateEvaluator.Evaluate(templateContext, "input-default-context", token, 0, null)'),
        (LEGACY_MANIFEST, 'TemplateEvaluator.Evaluate(templateContext, "input-default-context", token, 0, null, omitHeader: true)'),
    ]),
    ("manifest_rules", "input_notice", [
        ("Runner.Worker/ActionRunner.cs", "var userInputs = new HashSet<string>(StringComparer.OrdinalIgnoreCase)",
         "definition.Data?.Deprecated?.TryGetValue(input.Key, out message) == true",
         "var validInputs = new HashSet<string>(StringComparer.OrdinalIgnoreCase)",
         'validInputs.Add("entryPoint")', 'validInputs.Add("args")', "validInputs.Add(key)",
         "if (Action.Reference.Type == Pipelines.ActionSourceType.Repository)", "if (!validInputs.Contains(input))",
         "unexpectedInputs.Add(input)"),
    ]),
    ("manifest_rules", "container_parameter", [
        (CONTAINER_HANDLER, "if (stage == ActionRunStage.Main)", "if (!string.IsNullOrEmpty(Data.EntryPoint))",
         'container.ContainerEntryPoint = Inputs.GetValueOrDefault("entryPoint")', "if (Data.Arguments != null)",
         'container.ContainerEntryPointArgs = Inputs.GetValueOrDefault("args")'),
    ]),
    ("manifest_rules", "docker_binding", [
        (MANIFEST, 'Evaluate(templateContext, "container-runs-env", token', "templateContext.Errors.Check();",
         "result[key.Value] = value.Value;"),
        *((f"Sdk/{parser}/ObjectTemplating/TemplateEvaluator.cs",
           "var keys = new HashSet<String>(StringComparer.OrdinalIgnoreCase);",
           "if (!keys.Add(nextKey.Value))", "m_unraveler.SkipMappingValue();")
          for parser in ("DTObjectTemplating", "WorkflowParser")),
        (CONTAINER_HANDLER, "var evaluatedEnv = manifestManager.EvaluateContainerEnvironment(",
         "if (!this.Environment.ContainsKey(env.Key))", "this.Environment[env.Key] = env.Value;"),
    ]),
    ("manifest_rules", "output_field metadata_context", [
        (STEP_EXECUTORS[1], 'if (outputDefinition.TryGetValue("value", out var val))',
         'val.AssertString("output value")', 'ExecutionContext.SetOutput(outputName, outputValue.Value, out _);'),
        (MANIFEST, 'Evaluate(templateContext, "container-runs-env", token'),
    ]),
    ("manifest_rules", "root_field run_field run_member step_field step_shape", [
        *((path, "switch (propertyName.Value)", 'var runsKey = run.Key.AssertString("runs key").Value;',
           "switch (runsKey)") for path in (MANIFEST, LEGACY_MANIFEST)),
        *(anchor for parser in ("DTObjectTemplating", "WorkflowParser")
          for anchor in (
              (f"Sdk/{parser}/ObjectTemplating/TemplateReader.cs",
               "var keys = new HashSet<String>(StringComparer.OrdinalIgnoreCase);",
              "if (m_schema.TryMatchKey(mappingDefinitions, nextKey.Value, out String nextValueType))",
              "else if (mappingDefinitions.Count == 1 && !hasExpressionKey)",
              "if (property.Value.Required)", "if (!keys.Contains(property.Key))"),
              (f"Sdk/{parser}/ObjectTemplating/Schema/MappingDefinition.cs", ">(StringComparer.Ordinal)"),
              (f"Sdk/{parser}/ObjectTemplating/Schema/TemplateSchema.cs",
               "if (definition.Properties.TryGetValue(name,", "definitions.RemoveAt(i);"),
          )),
        (CONVERTER, "var step = stepsItem.AssertMapping(", "switch (propertyName.Value)", "if (run != null)"),
    ]),
    ("manifest_rules", "classify_action_handler", [
        (MANIFEST, "if (usingToken != null)", "else if (pluginToken != null)",
         "return new PluginActionExecutionData()", "throw new ArgumentOutOfRangeException(",
         "throw new NotSupportedException(\"Missing 'using' value."),
    ]),
    ("outcome_rules", "status_function condition_gate", [
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs",
         'return $"{PipelineTemplateConstants.Success}()";', "var hasStatusFunction = node.Traverse().Any(",
         *(f"String.Equals(function.Name, PipelineTemplateConstants.{name}, StringComparison.OrdinalIgnoreCase)"
           for name in ("Always", "Cancelled", "Failure", "Success")),
         'return hasStatusFunction ? condition : $"{PipelineTemplateConstants.Success}() && ({condition})";'),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConstants.cs",
         *(f'public const String {name} = "{name.lower()}";' for name in ("Always", "Cancelled", "Failure", "Success"))),
    ]),
    ("outcome_rules", "status_value", [
        ("Runner.Worker/Expressions/AlwaysFunction.cs", "return true;"),
        ("Runner.Worker/Expressions/CancelledFunction.cs", "executionContext.JobContext.Status ?? ActionResult.Success",
         "return jobStatus == ActionResult.Cancelled;"),
        *((f"Runner.Worker/Expressions/{name}Function.cs",
           "executionContext.IsEmbedded && executionContext.Stage == ActionRunStage.Main",
           'executionContext.GetGitHubContext("action_status")) ?? ActionResult.Success',
           "executionContext.JobContext.Status ?? ActionResult.Success",
           f"return actionStatus == ActionResult.{name};", f"return jobStatus == ActionResult.{name};")
          for name in ("Success", "Failure")),
        ("Runner.Worker/Handlers/CompositeActionHandler.cs",
         'step.ExecutionContext.SetGitHubContext("action_status", actionResult.ToString().ToLowerInvariant());'),
    ]),
    ("outcome_rules", "step_context", [
        (EXECUTION, 'if (!string.IsNullOrEmpty(ContextName) && !ContextName.StartsWith("__", StringComparison.Ordinal))',
         'if (string.IsNullOrEmpty(ContextName) || ContextName.StartsWith("__", StringComparison.Ordinal))',
         "child.DeferredOutputs = new Dictionary<string, string>()", "child.DeferOutcomeConclusion = true",
         "Global.StepsContext.SetOutput(ScopeName, ContextName, kvp.Key, kvp.Value, out _)"),
        (BACKGROUND, "entry.Step.ExecutionContext.FlushDeferredOutputs()",
         "entry.Step.ExecutionContext.FlushDeferredOutcomeConclusion()"),
        ("Runner.Worker/ActionCommandManager.cs", "context.DeferredOutputs[outputName] = command.Data"),
        ("Runner.Worker/FileCommandManager.cs", "context.DeferredOutputs[pair.Key] = pair.Value"),
        ("Runner.Worker/StepsContext.cs", '{ "outputs", new DictionaryContextData() }',
         'step["outcome"] = new StringContextData', 'step["conclusion"] = new StringContextData'),
        ("Sdk/DTPipelines/Pipelines/ContextData/DictionaryContextData.cs",
         "key = m_list[index].Key", "m_list[index] = new DictionaryContextDataPair(key, value)"),
    ]),
    ("outcome_rules", "output_key", [
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateEvaluator.cs",
         "TemplateEvaluator.Evaluate(context, PipelineTemplateConstants.JobOutputs, token",
         'var mapping = token.AssertMapping("outputs")', 'pair.Key.AssertString("output key")',
         "new Dictionary<String, String>(StringComparer.OrdinalIgnoreCase)"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/TemplateEvaluator.cs",
         "var keys = new HashSet<String>(StringComparer.OrdinalIgnoreCase)", "if (!keys.Add(nextKey.Value))",
         "TemplateStrings.ValueAlreadyDefined(nextKey.Value)"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/Schema/StringDefinition.cs",
         "else if (RequireNonEmpty)", "if (!String.IsNullOrEmpty(value))"),
        ("Runner.Worker/ExecutionContext.cs",
         "JobOutputs = new Dictionary<string, VariableValue>(StringComparer.OrdinalIgnoreCase)"),
        ("Runner.Worker/JobRunner.cs", "result, jobContext.JobOutputs, jobContext.Global.StepsResult",
         "new JobCompletedEvent(message.RequestId, message.JobId, result, jobContext.JobOutputs,"),
    ]),
    ("outcome_rules", "publication finalization_failed", [
        ("Runner.Worker/JobExtension.cs", "if (string.IsNullOrEmpty(output.Value))",
         "!string.Equals(output.Value, HostContext.SecretMasker.MaskSecrets(output.Value))",
         "jobContext.JobOutputs[output.Key] = output.Value;",
         "environmentUrlToken.AssertString(", "HostContext.SecretMasker.MaskSecrets(environmentUrl.Value)",
         "jobContext.ActionsEnvironment.Url = environmentUrlToken;",
         "Fail to evaluate job outputs", "Failed to evaluate environment url",
         "TaskResultUtil.MergeTaskResults(jobContext.Result, TaskResult.Failed)"),
        ("Runner.Worker/JobRunner.cs", "jobContext.ActionsEnvironment?.Url is StringToken urlStringToken"),
    ]),
    ("record_rules", "recover_logs recovery_target", [
        (DISPATCH, "if (completedTask != workerProcessTask)", "await TryUploadUnfinishedLogs(message);",
         "if (logs.Length == 0)", "SingleOrDefault(x => string.Equals(x.Name, WellKnownServiceEndpointNames.SystemVssConnection))",
         "if (server is IJobServer jobServer)", "if (this._isRunServiceJob)", "return await GetRunServerAsync(systemConnection);",
         "timelineId != timeline.Id", "timeline.Records.FirstOrDefault(x => x.Id == logRecordId)",
         "if (record != null)", "if (record.Log == null)", "record.Log = await jobServer.CreateLogAsync(",
         "updatedRecords.Add(record.Clone());", "await jobServer.AppendLogContentAsync(",
         "if (updatedRecords.Count > 0)", "await jobServer.UpdateTimelineRecordsAsync("),
        ("Runner.Common/JobServer.cs", "public sealed class JobServer : RunnerService, IJobServer",
         "includeRecords: true, cancellationToken: cancellationToken"),
        ("Runner.Common/RunServer.cs", "public sealed class RunServer : RunnerService, IRunServer"),
        ("Sdk/DTGenerated/Generated/TaskHttpClientBase.cs", "public virtual Task<Timeline> GetTimelineAsync(",
         'new Guid("83597576-cc2c-453c-bea6-2882ae6a1653")', 'queryParams.Add("includeRecords", includeRecords.Value.ToString());'),
    ]),
    ("record_rules", "artifact_ordinal artifact_scheme artifact_digest", [
        ("Runner.Worker/ArtifactsListFileCommand.cs", "aggregate.Values.OrderBy(v => v.Name, StringComparer.Ordinal)"),
        ("Runner.Worker/CreateArtifactsFileCommand.cs",
         r'@"^[A-Za-z][A-Za-z0-9+.\-]*://"',
         r'@"^(?<ref>.+)@(?<algo>sha(?:256|384|512)):(?<hex>[0-9a-fA-F]+)$"',
         "if (s_schemeRegex.IsMatch(trimmed))", "var ociMatch = s_ociDigestSuffixRegex.Match(trimmed);",
         "if (ociMatch.Success && IsExpectedHexLength(", '"sha256" => 64', '"sha384" => 96', '"sha512" => 128',
         "expected > 0 && hex.Length == expected", "subject = ParseLine(trimmed, workspaceRoot, container);",
         "parsed.Add((lineNumber, subject));", "foreach (var (lineNumber, subject) in parsed)"),
    ]),
    ("record_rules", "step_telemetry step_issue issue_fits step_seconds", [
        ("Runner.Worker/ExecutionContext.cs", "if (!_stepTelemetryPublished)",
         "if (!string.IsNullOrEmpty(StepTelemetry?.Type))", "if (!IsEmbedded)",
         "StepTelemetry.Result = _record.Result;", "StepTelemetry.ExecutionTimeInSeconds = (int)Math.Ceiling(",
         "issue.Type == IssueType.Error || issue.Type == IssueType.Warning", "!string.IsNullOrEmpty(issue.Message)",
         "_maxIssueCountInTelemetry = 3;", "_maxIssueMessageLengthInTelemetry = 256;",
         "StepTelemetry.ErrorMessages.Add(issueTelemetry);", "StepTelemetry.ErrorMessages.Count >= _maxIssueCountInTelemetry",
         "Global.StepsTelemetry.Add(StepTelemetry);", "child.StepTelemetry.StepId = recordId;",
         "child.StepTelemetry.Stage = stage.ToString();", "child.StepTelemetry.StepContextName = child.GetFullyQualifiedContextName();"),
        ("Sdk/DTWebApi/WebApi/ActionsStepTelemetry.cs", "this.ErrorMessages = new List<string>();",
         "public bool IsEmbedded", "public int? ExecutionTimeInSeconds", "public TaskResult? Result"),
        ("Sdk/DTWebApi/WebApi/JobEvent.cs", "public List<ActionsStepTelemetry> ActionsStepsTelemetry"),
        ("Runner.Worker/JobRunner.cs", "jobContext.Global.StepsTelemetry, jobContext.Global.JobTelemetry"),
        ("Runner.Worker/Handlers/Handler.cs", "ExecutionContext.StepTelemetry.Type = \"repository\";"),
        ("Runner.Worker/Handlers/CompositeActionHandler.cs", "ExecutionContext.StepTelemetry.StepCount = steps.Count;",
         "ExecutionContext.CreateEmbeddedChild(childScopeName, stepData.ContextName"),
        ("Runner.Worker/Handlers/ContainerActionHandler.cs", "ExecutionContext.StepTelemetry.HasPostStep = Data.HasPost;"),
        ("Runner.Worker/Handlers/NodeScriptActionHandler.cs", "ExecutionContext.StepTelemetry.Type = nodeRuntimeVersion;"),
    ]),
    ("record_rules", "annotation_cut annotation_fields", [
        ("Runner.Worker/Handlers/OutputManager.cs", "_container = container ?? executionContext.Global.Container;",
         "_commandManager.TryProcessCommand(_executionContext, line, _container)"),
        ("Runner.Worker/ActionCommandManager.cs", "if (!string.IsNullOrEmpty(file))",
         "file = container.TranslateToHostPath(file);", 'context.GetGitHubContext("workspace")',
         'context.GetGitHubContext("repository")', "IOUtil.MakeRelative(file, repoPath)",
         "!string.Equals(relativeSourcePath, file, IOUtil.FilePathStringComparison)",
         'command.Properties["repo"] = repoName;', "if (!string.IsNullOrEmpty(relativeSourcePath))"),
        ("Runner.Sdk/Util/IOUtil.cs", "public static string MakeRelative(string path, string folder)",
         "if (!path.StartsWith(folder, IOUtil.FilePathStringComparison))", "if (path.Length == folder.Length)",
         "if (folder.Length > 0 && folder[folder.Length - 1] == Path.DirectorySeparatorChar)",
         "else if (path[folder.Length] == Path.DirectorySeparatorChar)", "return path.Substring(folder.Length);",
         "return path.Substring(folder.Length + 1);", "return StringComparison.Ordinal;"),
    ]),
    ("record_rules", "annotation_axis annotation_columns", [
        ("Runner.Worker/ActionCommandManager.cs", "public static void ValidateLinesAndColumns(",
         "int.TryParse(line, out int lineNumber)", "int.TryParse(endColumn, out int endColumnNumber)",
         "if (hasEndLine && !hasStartLine)", "if (hasEndColumn && !hasStartColumn)",
         "if (!hasStartLine && hasColumn)", "if (hasEndLine && line != endLine && hasColumn)",
         "endLineNumber < lineNumber", "endColumnNumber < columnNumber"),
    ]),
    ("record_rules", "issue_owner", [
        (EXECUTION, "_embeddedIssueCollector = embedded ? parent._embeddedIssueCollector : new();",
         'Global.Variables.GetBoolean("RunService.FixEmbeddedIssues")', "embeddedIssueCollector: _embeddedIssueCollector",
         "child._embeddedIssueCollector = embeddedIssueCollector;", "_embeddedIssueCollector.Add(issue);",
         "AddIssue(issue, ExecutionContextLogOptions.None);", "if (_record.RecordType == ExecutionContextType.Task)",
         "Global.Variables.GetBoolean(Constants.Runner.Features.SendJobLevelAnnotations)"),
        ("Runner.Common/Constants.cs", 'SendJobLevelAnnotations = "actions_send_job_level_annotations"'),
    ]),
    ("record_rules", "retain_issue", [
        (EXECUTION, "private const int _maxCountPerIssueType = 10;",
         "previousCountForIssueType = _record.ErrorCount;", "previousCountForIssueType = _record.WarningCount;",
         "previousCountForIssueType = _record.NoticeCount;",
         "if (!this.IsEmbedded && previousCountForIssueType < _maxCountPerIssueType)", "_record.Issues.Add(issue);"),
    ]),
    ("record_rules", "issue_category", [
        (EXECUTION, "IsInfrastructureIssue = true, Category = category",
         "!this.IsEmbedded && previousCountForIssueType < _maxCountPerIssueType",
         "if (_record.RecordType == ExecutionContextType.Task)", "var annotation = issue.ToAnnotation();",
         "if (annotation.Value.IsInfrastructureIssue && string.IsNullOrEmpty(Global.InfrastructureFailureCategory))",
         "Global.InfrastructureFailureCategory = issue.Category;"),
        ("Sdk/RSWebApi/Contracts/IssueExtensions.cs", "string.IsNullOrWhiteSpace(issueMessage)",
         "IsInfrastructureIssue = issue.IsInfrastructureIssue ?? false"),
        ("Sdk/RSWebApi/Contracts/Annotation.cs", 'DataMember(Name = "isInfrastructureIssue", EmitDefaultValue = false)'),
        (WORKER, "infrastructureFailureCategory: jobContext.Global.InfrastructureFailureCategory"),
        (CLIENT, "InfrastructureFailureCategory = infrastructureFailureCategory"),
        ("Sdk/RSWebApi/Contracts/CompleteJobRequest.cs",
         'DataMember(Name = "infrastructureFailureCategory", EmitDefaultValue = false)'),
    ]),
    ("record_rules", "annotation_numbers annotation_log_line_fallback annotation_message annotation_path", [
        ("Sdk/RSWebApi/Contracts/IssueExtensions.cs", "string.IsNullOrWhiteSpace(issueMessage)",
         "issue.Data.TryGetValue(RunIssueKeys.Message, out issueMessage)", "!string.IsNullOrWhiteSpace(path)",
         "int.TryParse(numberString, out var number)", "RunIssueKeys.Line) ?? 0", "RunIssueKeys.EndLine) ?? lineNumber",
         "RunIssueKeys.Col) ?? 0", "RunIssueKeys.EndColumn) ?? columnNumber",
         "path == null && lineNumber == 0 && logLineNumber != 0", "endLineNumber = logLineNumber;"),
        ("Sdk/RSWebApi/Contracts/IssueKeys.cs", 'string LogLineNumber = "logFileLineNumber";',
         'string Message = "message";', 'string File = "file";'),
    ]),
    ("outcome_rules", "job_completion", [
        (DISPATCH, "if (!TaskResultUtil.IsValidReturnCode(returnCode))", "await ForceFailJob(rs, message, unhandledExceptionIssue)",
         "var annotation = issue.ToAnnotation()", "TaskResult.Failed, outputs: null, stepResults: null, jobAnnotations: jobAnnotations",
         "resultOnAbandonOrCancel = TaskResult.Canceled"),
        ("Sdk/RSWebApi/Contracts/IssueExtensions.cs", "case IssueType.Error:", "return AnnotationLevel.FAILURE;"),
        ("Runner.Worker/JobExtension.cs", 'jobContext.CreateChild(Guid.NewGuid(), "Set up job"', "context.Start()"),
    ]),
    ("outcome_rules", "evaluate_continue", [
        *((path, "if (step.ExecutionContext.CommandResult != null)",
           "step.ExecutionContext.ApplyContinueOnError(step.ContinueOnError);") for path in STEP_EXECUTORS),
        (EXECUTION, "if (Result != TaskResult.Failed)", "var continueOnError = false;",
         "templateEvaluator.EvaluateStepContinueOnError(continueOnErrorToken, ExpressionValues, ExpressionFunctions)",
         "an error occurred when attempting to determine whether to continue on error.", "if (continueOnError)"),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateEvaluator.cs",
         "public Boolean EvaluateStepContinueOnError(", "if (token != null && token.Type != TokenType.Null)",
         "TemplateEvaluator.Evaluate(context, PipelineTemplateConstants.BooleanStepsContext, token",
         "PipelineTemplateConverter.ConvertToStepContinueOnError(context, token)", "return result ?? false;"),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConverter.cs",
         "internal static Boolean? ConvertToStepContinueOnError(", 'token.AssertBoolean($"step {PipelineTemplateConstants.ContinueOnError}")'),
    ]),
    ("outcome_rules", "step_outcome step_conclusion", [
        ("Runner.Worker/StepsRunner.cs", "CompleteStep(step, TaskResult.Skipped",
         "step.ExecutionContext.Result = TaskResult.Canceled", "ApplyContinueOnError(step.ContinueOnError)"),
        (EXECUTION, "(Outcome ?? Result ?? TaskResult.Succeeded).ToActionResult()",
         "(Result ?? TaskResult.Succeeded).ToActionResult()", "if (Result != TaskResult.Failed)",
         "if (continueOnError)", "Outcome = Result;", "Result = TaskResult.Succeeded;"),
        ("Runner.Worker/Handlers/CompositeActionHandler.cs", "SetStepConclusion(step, TaskResult.Canceled)",
         "SetStepConclusion(step, TaskResult.Failed)", "ApplyContinueOnError(step.ContinueOnError)"),
    ]),
    ("outcome_rules", "report_status", [
        (EXECUTION, "Conclusion = _record.Result ?? TaskResult.Succeeded"),
        ("Sdk/DTWebApi/WebApi/TaskResult.cs", "Succeeded", "Failed", "Canceled", "Skipped"),
    ]),
    ("matcher_rules", "coordinate", [
        ("Runner.Worker/Handlers/OutputManager.cs",
         "int.TryParse(match.Line, NumberStyles.None, CultureInfo.InvariantCulture, out var line)",
         "int.TryParse(match.Column, NumberStyles.None, CultureInfo.InvariantCulture, out var column)"),
    ]),
    ("matcher_rules", "stream_slot reset_on_gap", [
        *[(f"Runner.Worker/Handlers/{name}.cs", "var stdoutManager = new OutputManager(",
           "var stderrManager = new OutputManager(", "StepHost.OutputDataReceived += stdoutManager.OnDataReceived;",
           "StepHost.ErrorDataReceived += stderrManager.OnDataReceived;")
          for name in ("ScriptHandler", "NodeScriptActionHandler")],
        ("Runner.Worker/Handlers/ContainerActionHandler.cs", "var stdoutManager = new OutputManager(",
         "var stderrManager = new OutputManager(", "container, stdoutManager.OnDataReceived, stderrManager.OnDataReceived)"),
        ("Runner.Worker/Handlers/OutputManager.cs", "_executionContext.GetMatchers().Select(x => new IssueMatcher(x, _timeout))"),
        ("Runner.Worker/IssueMatcher.cs", "_state[i - 1] = null;", "_state[i] = null;"),
    ]),
    ("matcher_rules", "reset_other_owner", [
        ("Runner.Worker/Handlers/OutputManager.cs", "if (match != null)",
         "foreach (var otherMatcher in matchers.Where(x => !object.ReferenceEquals(x, matcher)))",
         "otherMatcher.Reset();", "var issue = ConvertToIssue(match);"),
    ]),
    ("matcher_rules", "position keep_partial", [
        ("Runner.Worker/ExecutionContext.cs", "newMatchers.Add(matcher);", "root._matchers = newMatchers.ToArray();",
         "root._onMatcherChanged(null, new MatcherChangedEventArgs(matcher))"),
        ("Runner.Worker/Handlers/OutputManager.cs", "_executionContext.GetMatchers().Select(x => new IssueMatcher(x, _timeout))",
         "if (_commandManager.TryProcessCommand(_executionContext, line, _container))", "otherMatcher.Reset();",
         "newMatchers.Add(new IssueMatcher(e.Config, _timeout));", "newMatchers.AddRange(_matchers.Where"),
        ("Runner.Worker/IssueMatcher.cs", "_state[i - 1] = null;", "_state[i] = null;"),
    ]),
    ("matcher_rules", "advance_action", [("Runner.Worker/IssueMatcher.cs", "if (pattern.Loop)", "isFirst || !isLast")]),
    ("policy", "single_job completed_exit", [
        (RUNNER, 'GetEnvironmentVariable("ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED")',
         "command.RunOnce || settings.Ephemeral || returnJobResultForHosted",
         "if (returnRunOnceJobResult)", "TaskResultUtil.TranslateToReturnCode(jobResult)"),
        (DISPATCH, "_runOnceJobCompleted.TrySetResult(jobResult)"),
        ("Runner.Common/Util/TaskResultUtil.cs", "_returnCodeOffset = 100", "return _returnCodeOffset + (int)result"),
        (f"{AGENT_MESSAGES}/TaskResult.cs", "Succeeded = 0", "SucceededWithIssues = 1", "Failed = 2",
         "Canceled = 3", "Skipped = 4", "Abandoned = 5"),
    ]),
    ("policy", "version_exit", [
        ("Runner.Listener/Program.cs", "catch (AccessDeniedException e) when (e.ErrorCode == 1)",
         "GetEnvironmentVariable(Constants.Variables.Actions.ReturnVersionDeprecatedExitCode)",
         "return Constants.Runner.ReturnCode.RunnerVersionDeprecated;", "return Constants.Runner.ReturnCode.TerminatedError;"),
        ("Runner.Common/Constants.cs", 'ReturnVersionDeprecatedExitCode = "ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE"',
         "RunnerVersionDeprecated = 7", "TerminatedError = 1"),
    ]),
    ("policy", "refresh_broker_token", [
        ("Sdk/Common/Common/RawHttpMessageHandler.cs", "this.Credentials is NoOpCredentials ? 0 : m_maxAuthRetries",
         "responseWrapper.StatusCode == HttpStatusCode.Unauthorized",
         "responseWrapper.StatusCode == HttpStatusCode.ProxyAuthenticationRequired",
         "if (!isUnAuthorized && !lastResponseDemandedProxyAuth)", "m_tokenProvider?.InvalidateToken(token)",
         "if (retries == 0 || retries < m_maxAuthRetries)", "m_tokenProvider.GetTokenAsync(token, tokenSource.Token)",
         "private const Int32 m_maxAuthRetries = 3;", "tokenSource = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken)"),
        (BROKER_LISTENER, "HostContext.AllowAuthMigration", "ex is not TaskAgentSessionConflictException",
         "HostContext.DeferAuthMigration(TimeSpan.FromMinutes(60)", "TimeSpan.FromSeconds(30)"),
    ]),
    ("policy", "unhandled_exit", [("Runner.Worker/StepsRunner.cs", "ApplyContinueOnError(step.ContinueOnError)")]),
    ("backoff_rules", "service_delay", [
        ("Runner.Worker/ContainerOperationProvider.cs", "var retryCount = 0;",
         "BackoffTimerHelper.GetExponentialBackoff(retryCount, TimeSpan.FromSeconds(2), TimeSpan.FromSeconds(32), TimeSpan.FromSeconds(2))",
         "await Task.Delay(backoff, executionContext.CancellationToken);", "retryCount++;"),
        ("Sdk/Common/Common/Utility/BackoffTimerHelper.cs", "deltaBackoff.TotalMilliseconds * 0.8",
         "deltaBackoff.TotalMilliseconds * 1.2", "(Math.Pow(2.0, (Double)attempt) - 1.0) * randomBackoff",
         "Math.Min(minBackoff.TotalMilliseconds + additionalBackoff, maxBackoff.TotalMilliseconds)"),
    ]),
    ("resource_rules", "workspace_clean", [
        ("Sdk/DTPipelines/Pipelines/PipelineConstants.cs", 'String All = "all";',
         'String Resources = "resources";', 'String Outputs = "outputs";'),
        (PIPELINE_DIRECTORY, "workspace?.Clean, PipelineConstants.WorkspaceCleanOptions.All, StringComparison.OrdinalIgnoreCase",
         "workspace?.Clean, PipelineConstants.WorkspaceCleanOptions.Resources, StringComparison.OrdinalIgnoreCase",
         "workspace?.Clean, PipelineConstants.WorkspaceCleanOptions.Outputs, StringComparison.OrdinalIgnoreCase"),
        ("Runner.Worker/TrackingConfig.cs", "RepositoryName = repoFullName;",
         "WorkspaceDirectory = Path.Combine(PipelineDirectory, repoName);", "RepositoryPath = WorkspaceDirectory"),
        ("Runner.Worker/TrackingManager.cs", "IOUtil.LoadObject<TrackingConfig>(file);", "IOUtil.SaveObject(value, file);"),
        ("Runner.Common/Constants.cs", 'PipelineMappingDirectory = "_PipelineMapping";',
         'TrackingConfigFile = "PipelineFolder.json";'),
    ]),
    ("resource_rules", "workspace_remove", [
        (PIPELINE_DIRECTORY, "var allDirectories = Directory.GetDirectories(",
         "foreach (var repository in trackingConfig.Repositories)",
         "allDirectories.Remove(Path.Combine(HostContext.GetDirectory(WellKnownDirectory.Work), repository.Value.RepositoryPath));",
         "foreach (var deleteDir in allDirectories)", 'DeleteDirectory(executionContext, "untracked dir", deleteDir);'),
    ]),
    # Local safety addition for a job-writable tracking file. The original
    # prefix check alone does not reject a parent component in a stored path.
    ("resource_rules", "workspace_component", [
        (PIPELINE_DIRECTORY, "repositoryPath.StartsWith(pipelineDirectory + Path.DirectorySeparatorChar)",
         "existingConfig.Repositories[repositoryFullName].RepositoryPath = repositoryRelativePath;",
         "existingConfig.WorkspaceDirectory = repositoryRelativePath;"),
    ]),
    ("resource_rules", "container_image_offset", [
        (CONVERTER, 'result.Image.StartsWith("docker://", StringComparison.Ordinal)',
         'result.Image = result.Image.Substring("docker://".Length);'),
    ]),
    ("resource_rules", "container_commands", [
        (EXECUTION, "context.Global.Variables.GetBoolean(Constants.Runner.Features.ServiceContainerCommand) ?? false",
         '|| StringUtil.ConvertToBoolean(Environment.GetEnvironmentVariable("ACTIONS_SERVICE_CONTAINER_COMMAND"))'),
        ("Runner.Common/Constants.cs", 'ServiceContainerCommand = "actions_service_container_command";'),
        (TEMPLATE_EVALUATOR, "PipelineTemplateConverter.ConvertToJobContainer(context, token);",
         "ConvertToJobServiceContainers(context, token, allowServiceContainerCommand: AllowServiceContainerCommand)"),
        (CONVERTER, "bool allowServiceContainerCommand = false)", "if (!allowServiceContainerCommand)",
         "case PipelineTemplateConstants.Entrypoint:", "case PipelineTemplateConstants.Command:",
         "ConvertToJobContainer(context, servicePair.Value, allowExpressions, allowServiceContainerCommand)"),
    ]),
    ("resource_rules", "container_selection", [
        (CONVERTER, "if (String.IsNullOrEmpty(containerLiteral.Value))", "if (String.IsNullOrEmpty(result.Image))",
         'var containerMapping = value.AssertMapping($"{PipelineTemplateConstants.Container}");'),
        (JOB_EXTENSION, "ValidateJobContainer(container);", "if (serviceContainer == null)",
         "will not be started because the container definition has an empty image.",
         "StringUtil.ConvertToBoolean(Environment.GetEnvironmentVariable(Constants.Variables.Actions.RequireJobContainer)) && container == null"),
        ("Runner.Common/Constants.cs", 'RequireJobContainer = "ACTIONS_RUNNER_REQUIRE_JOB_CONTAINER";'),
    ]),
    ("resource_rules", "service_health", [
        ("Runner.Worker/ContainerOperationProvider.cs", "var unhealthyContainers = new List<ContainerInfo>();",
         "unhealthyContainers.Add(container);", "if (unhealthyContainers.Count > 0)",
         "options: healthCheck)).FirstOrDefault();", "if (string.IsNullOrEmpty(serviceHealth))",
         'while (string.Equals(serviceHealth, "starting", StringComparison.OrdinalIgnoreCase))',
         'return string.Equals(serviceHealth, "healthy", StringComparison.OrdinalIgnoreCase);'),
    ]),
    ("resource_rules", "port_declaration", [
        ("Runner.Worker/Container/ContainerInfo.cs", "foreach (var port in container.Ports)",
         "UserPortMappings[port] = port;", "_userPortMappings = new Dictionary<string, string>();"),
        ("Runner.Worker/Container/DockerCommandManager.cs", "foreach (var port in container.UserPortMappings)",
         'dockerOptions.Add($"-p {port.Value}");'),
        ("Runner.Worker/Container/ContainerHooks/HookInput.cs",
         "PortMappings = container.UserPortMappings.Select(p => p.Value).ToList();"),
    ]),
    ("resource_rules", "service_port_component", [
        ("Runner.Worker/ContainerOperationProvider.cs", "container.AddPortMappings(await _dockerManager.DockerPort(",
         '(service["ports"] as DictionaryContextData)[port.ContainerPort] = new StringContextData(port.HostPort);'),
        ("Runner.Worker/Container/DockerUtil.cs", r"^(?<{targetPort}>\\d+)/(?<{proto}>\\w+) -> (?<{host}>.+):(?<{hostPort}>\\d+)$",
         "m.Groups[hostPort].Value", "m.Groups[targetPort].Value", "m.Groups[proto].Value"),
    ]),
    ("resource_rules", "alias_match_kind job_alias_route sidecar_fallback", [
        ("Sdk/DTPipelines/Pipelines/AgentJobRequestMessage.cs", "if (JobContainer is StringToken jobContainerStringToken)",
         "Resources?.Containers.SingleOrDefault(", "StringComparison.OrdinalIgnoreCase",
         "JobServiceContainers == null || JobServiceContainers.Type == TokenType.Null",
         "m_jobSidecarContainers?.Count > 0", "Resources.Containers.Single(",
         "var environment = resource.Environment;", "var volumes = resource.Volumes;"),
        ("Sdk/DTPipelines/Pipelines/Resource.cs", 'DataMember(Name = "Properties"'),
        ("Sdk/DTPipelines/Pipelines/ContainerResource.cs", 'public const String Env = "env";',
         "this.Properties.Get<String>(ContainerPropertyNames.Image)"),
    ]),
    ("registry_rules", "github_registry_destination registry_auth_source", [
        ("Runner.Worker/ContainerOperationProvider.cs", 'RegistryServer.Equals("ghcr.io", StringComparison.OrdinalIgnoreCase)',
         'RegistryServer.Equals("containers.pkg.github.com", StringComparison.OrdinalIgnoreCase)',
         "GetSettings().IsHostedServer", "if (!registryIsTokenCompatible || !isFallbackTokenFromHostedGithub)",
         "string.IsNullOrEmpty(container.RegistryAuthUsername) && string.IsNullOrEmpty(container.RegistryAuthPassword)",
         'container.RegistryAuthUsername = executionContext.GetGitHubContext("actor")',
         'container.RegistryAuthPassword = executionContext.GetGitHubContext("token")',
         "containers.ForEach(container => UpdateRegistryAuthForGitHubToken(executionContext, container))"),
    ]),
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
    ("backoff_rules", "lease_timeout", [
        (DISPATCH, "RefreshConnectionAsync(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(30))",
         "SetConnectionTimeout(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(60))"),
        ("Runner.Common/RunnerServer.cs",
         "EstablishVssConnection(_requestConnection.Uri, _requestConnection.Credentials, timeout)",
         "_requestConnection.Settings.SendTimeout = timeout;"),
        ("Runner.Sdk/Util/VssUtil.cs", 'Environment.GetEnvironmentVariable("GITHUB_ACTIONS_RUNNER_HTTP_TIMEOUT")'),
    ]),
    ("service_rules", "legacy_lease_action legacy_renewal_fault legacy_renewal_delay", [
        (DISPATCH, "TaskAgentJobRequest request = null;", "firstRenewRetryLimit = 5;",
         "await renewJobRequest;", "systemConnection, lockToken, resultOnAbandonOrCancel);",
         "catch (TaskAgentJobTokenExpiredException)", "catch (TaskAgentJobNotFoundException)",
         "if (firstRenewRetryLimit-- > 0)", "request.LockedUntil.Value + TimeSpan.FromMinutes(5) - DateTime.UtcNow;",
         "if (remainingTime > TimeSpan.Zero)", "if (encounteringError > 5)",
         "GetRandomBackoff(TimeSpan.FromSeconds(1), TimeSpan.FromSeconds(10))",
         "GetRandomBackoff(TimeSpan.FromSeconds(5), TimeSpan.FromSeconds(15))",
         "GetRandomBackoff(TimeSpan.FromSeconds(15), TimeSpan.FromSeconds(30))"),
        ("Sdk/DTWebApi/WebApi/TaskAgentJobRequest.cs", "public DateTime? LockedUntil"),
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "response.StatusCode != HttpStatusCode.NoContent",
         "HandleInvalidContentType<T>", "response.Content.Headers.ContentLength != 0"),
    ]),
    ("service_rules", "initial_dispatch renewal_due", [
        (DISPATCH, "Task.WhenAny(firstJobRequestRenewed.Task", "if (renewJobRequest.IsCompleted)",
         "jobRequestCancellationToken.IsCancellationRequested", "firstJobRequestRenewed.TrySetResult(0)",
         "HostContext.Delay(TimeSpan.FromSeconds(60), token)"),
    ]),
    ("syntax_rules", "context_token_kind template_token_kind", [(CONTEXT, "CaseSensitiveDictionary"), (TEMPLATE, "BasicExpression")]),
    ("syntax_rules", "sequence_splice", [
        (f"Sdk/{parser}/ObjectTemplating/TemplateUnraveler.cs",
         "m_current is BasicExpressionState basicExpressionState", "m_current.Parent is SequenceState)",
         "SequenceItemBasicExpression();", "if (value is SequenceToken nestedSequence)",
         "expressionState.Next(nestedSequence, isSequenceInsertion: true, removeBytes: removeBytes)",
         "return nestedSequenceState.Next();", "m_current.Parent.Parent is SequenceState)",
         "MappingValueBasicExpression();")
        for parser in ("DTObjectTemplating", "WorkflowParser")
    ] + [
        (f"Sdk/{parser}/ObjectTemplating/TemplateEvaluator.cs",
         "m_unraveler.AllowSequenceStart(definition.Expand, out SequenceToken sequence)", "sequence.Add(item);")
        for parser in ("DTObjectTemplating", "WorkflowParser")
    ]),
    ("syntax_rules", "mapping_route", [
        ("Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TemplateTokenJsonConverter.cs",
         "case TokenType.InsertExpression:", "new InsertExpressionToken(null, null, null)"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/TemplateUnraveler.cs", "parentMappingState.IsKey",
         "StartMappingInsertion();", "var nestedMapping = nestedValue as MappingToken;",
         "nestedValue is BasicExpressionToken basicExpression", "TemplateStrings.ExpectedMapping()",
         "TemplateStrings.DirectiveNotAllowed(insertExpressionState.Value.Directive)"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TemplateToken.cs", "if (templateToken is MappingToken mapping)",
         "context.Error(this, TemplateStrings.ExpectedMapping());"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/TemplateEvaluator.cs", "new HashSet<String>(StringComparer.OrdinalIgnoreCase)",
         "if (!keys.Add(nextKey.Value))", "TemplateStrings.ValueAlreadyDefined(nextKey.Value)",
         "m_unraveler.SkipMappingValue();"),
    ]),
    ("syntax_rules", "github_environment_value", [
        ("Runner.Worker/GitHubContext.cs", "_contextEnvAllowlist.Contains(data.Key)",
         "data.Value is StringContextData value", "data.Value is BooleanContextData booleanValue",
         "booleanValue.ToString()"),
        ("Sdk/DTPipelines/Pipelines/ContextData/BooleanContextData.cs", 'return m_value ? "true" : "false";'),
    ]),
    ("syntax_rules", "interpolation_escape", [
        *[(f"Sdk/{reader}/ObjectTemplating/TemplateReader.cs",
           "ExpressionUtility.StringEscape(literal.Value)", '.Replace("{", "{{")', '.Replace("}", "}}")')
          for reader in ("DTObjectTemplating", "WorkflowParser")],
        *[(f"{root}/Sdk/ExpressionUtility.cs", """value.Replace("'", "''")""")
          for root in (EXPRESSIONS, "Sdk/Expressions")],
    ]),
    ("syntax_rules", "interpolation_slot", [
        *[(f"Sdk/{reader}/ObjectTemplating/TemplateReader.cs",
           "if (segments.Count == 1)", 'format.Append("{" + argIndex.ToString(CultureInfo.InvariantCulture) + "}");',
           'args.Append(", ");', "args.Append(expression.Expression);", """format('{format}'{args})""")
          for reader in ("DTObjectTemplating", "WorkflowParser")],
        *[(f"{root}/ExpressionConstants.cs", 'AddFunction<Format>("format", 1, Byte.MaxValue);',
           "Int32 MaxLength = 21000;") for root in (EXPRESSIONS, "Sdk/Expressions")],
    ]),
    ("syntax_rules", "format_digit", [
        (f"{EXPRESSION_FUNCTIONS}/Format.cs", "ReadArgIndex(format, lbrace + 1, out Byte argIndex,",
         "Char.IsDigit(SafeCharAt(str, startIndex + length))", "if (length < 1)",
         "Byte.TryParse(str.Substring(startIndex, length), NumberStyles.None, CultureInfo.InvariantCulture, out result)"),
    ]),
    ("syntax_rules", "format_charge", [
        *[(path, "var memory = new MemoryCounter(this, context.Options.MaxMemory);",
           "memory.Add(str);", 'var str = PrefixValue("[]", ancestors);',
           'var str = PrefixValue("{}", ancestors);', 'return $": {value}";',
           'new String(\' \', level * 2)', 'new String(\' \', ancestors.Count * 2)')
          for path in (f"{EXPRESSION_FUNCTIONS}/ToJson.cs", "Sdk/Expressions/Sdk/Functions/ToJson.cs")],
        (f"{EXPRESSION_FUNCTIONS}/Format.cs", "new FormatResultBuilder(this, context, CreateMemoryCounter(context))",
         "if (value?.Length > 0)", "m_counter.Add(value);", "if (!String.IsNullOrEmpty(result))",
         "m_counter.Add(result);"),
        (f"{EXPRESSIONS}/Sdk/ExpressionNode.cs", "new MemoryCounter(this, context.Options.MaxMemory)"),
        (f"{EXPRESSIONS}/Sdk/MemoryCounter.cs", "StringBaseOverhead = 26;",
         "StringBaseOverhead + ((value?.Length ?? 0) * 2)", "amount += m_currentBytes;",
         "if (amount > m_maxBytes)"),
        ("Sdk/DTObjectTemplating/ObjectTemplating/Tokens/TemplateToken.cs", "MaxMemory = context.Memory.MaxBytes,"),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateEvaluator.cs",
         "Int32 MaxResultSize { get; set; } = 10 * 1024 * 1024;", "maxBytes: MaxResultSize"),
        ("Runner.Worker/ActionManifestManager.cs", "maxBytes: 10 * 1024 * 1024"),
        ("Runner.Worker/ActionManifestManagerLegacy.cs", "maxBytes: 10 * 1024 * 1024"),
    ]),
    ("syntax_rules", "format_slot", [
        (f"{EXPRESSION_FUNCTIONS}/Format.cs", "if (argIndex > Parameters.Count - 2)",
         "result.Append(argIndex, formatSpecifiers);", "return result.ToString();",
         "return lazy.Value;", "m_segments.Add(new Lazy<String>(() =>", "var argValue = m_cache[argIndex];",
         "m_node.Parameters[argIndex + 1].Evaluate(m_context);", "m_cache[argIndex] = argValue;",
         "if (String.IsNullOrEmpty(formatSpecifiers))", "ExpressionResources.InvalidFormatSpecifiers("),
    ]),
    ("syntax_rules", "context_comparer", [
        (CONTEXT, "Dictionary = 2;", "CaseSensitiveDictionary = 5;"),
        ("Sdk/DTPipelines/Pipelines/ContextData/PipelineContextDataJsonConverter.cs",
         "case PipelineContextDataType.Dictionary:", "newValue = new DictionaryContextData();",
         "case PipelineContextDataType.CaseSensitiveDictionary:", "newValue = new CaseSensitiveDictionaryContextData();"),
        (EXECUTION, "ExpressionValues[pair.Key] = pair.Value;"),
        ("Sdk/DTPipelines/Pipelines/ContextData/CaseSensitiveDictionaryContextData.cs",
         "var result = new CaseSensitiveDictionaryContextData();", "new Dictionary<String, Int32>(StringComparer.Ordinal)"),
    ]),
    ("syntax_rules", "expression_key", [
        (STEP_EXECUTORS[0], "var envContext = new CaseSensitiveDictionaryContextData();"),
        (STEP_EXECUTORS[1], "var envContext = new CaseSensitiveDictionaryContextData();",
         "ExecutionContext.StepEnvironmentOverrides.Contains(pair.Key)"),
        (f"{EXPRESSIONS}/Sdk/Operators/Index.cs", "obj.TryGetValue(index.StringIndex, out var result)"),
        (f"{EXPRESSIONS}/Sdk/Operators/And.cs", "return result.Value;"),
        (f"{EXPRESSIONS}/Sdk/Operators/Or.cs", "if (result.IsTruthy)", "return result?.Value;"),
        (f"{EXPRESSION_FUNCTIONS}/Case.cs", "return result.Value;", "return defaultResult.Value;"),
        ("Sdk/DTPipelines/Pipelines/ContextData/CaseSensitiveDictionaryContextData.cs",
         "new Dictionary<String, Int32>(StringComparer.Ordinal)", "Boolean IReadOnlyObject.TryGetValue(",
         "m_list[index] = new DictionaryContextDataPair(key, value);"),
        ("Sdk/DTPipelines/Pipelines/ContextData/DictionaryContextData.cs",
         "new Dictionary<String, Int32>(StringComparer.OrdinalIgnoreCase)"),
    ]),
    ("syntax_rules", "expression_parent", [
        (f"{EXPRESSIONS}/ExpressionConstants.cs", "Int32 MaxDepth = 50;"),
        (f"{EXPRESSIONS}/ExpressionParser.cs", "CheckMaxDepth(context, result);", "Int32 depth = 1)",
         "if (depth > ExpressionConstants.MaxDepth)", "CheckMaxDepth(context, parameter, depth + 1)",
         "if (node is And)", "if (operand is And nestedAnd)", "nestedAnd.Parameters",
         "else if (node is Or)", "if (operand is Or nestedOr)", "nestedOr.Parameters",
         "node.AddParameter(nestedParameter)", "node.AddParameter(operand)", "function.AddParameter(operand)",
         "PopOperator(context, TokenKind.StartGroup)"),
        (f"{EXPRESSIONS}/Tokens/Token.cs", "case TokenKind.StartIndex:", "case TokenKind.Dereference:",
         "return new Sdk.Operators.Index()", "case ExpressionConstants.Not:", "case ExpressionConstants.Equal:"),
    ]),
    ("syntax_rules", "collection_path", [
        ("Sdk/DTObjectTemplating/ObjectTemplating/ContextValueNode.cs",
         "return (context.State as TemplateContext).ExpressionValues[Name];"),
        ("Sdk/WorkflowParser/ObjectTemplating/ContextValueNode.cs",
         "return (context.State as TemplateContext).ExpressionValues[Name];"),
        *((f"{sdk}/Sdk/ExpressionUtility.cs", "else if (val is IReadOnlyObject)",
           "else if (val is IReadOnlyArray)", "return val;") for sdk in (EXPRESSIONS, "Sdk/Expressions")),
        *((f"{sdk}/EvaluationResult.cs",
           "return AbstractEqual(Value, right.Value) || AbstractGreaterThan(Value, right.Value);",
           "return AbstractEqual(Value, right.Value) || AbstractLessThan(Value, right.Value);",
           "return Object.ReferenceEquals(canonicalLeftValue, canonicalRightValue);")
          for sdk in (EXPRESSIONS, "Sdk/Expressions")),
        *((f"{sdk}/Sdk/Functions/Contains.cs", "array.Count > 0)", "if (right.AbstractEqual(itemResult))")
          for sdk in (EXPRESSIONS, "Sdk/Expressions")),
        *((f"{sdk}/Sdk/Operators/Index.cs", "result.Add(nestedObjectValue);",
           "result.Add(nestedArray[index.IntegerIndex]);") for sdk in (EXPRESSIONS, "Sdk/Expressions")),
    ]),
    # The pin delegates string escaping to Json.NET. The three code points
    # are from 13.0.3, Src/Newtonsoft.Json/Utilities/JavaScriptUtils.cs.
    ("syntax_rules", "json_line_escape", [
        ("Sdk/Sdk.csproj", '<PackageReference Include="Newtonsoft.Json" Version="13.0.3" />'),
        (f"{EXPRESSION_FUNCTIONS}/ToJson.cs", "JsonUtility.ToString(key.ConvertToString())",
         "str = JsonUtility.ToString(value.Value);"),
        ("Sdk/WebApi/WebApi/JsonUtility.cs", "using Newtonsoft.Json;",
         "return ToString(toSerialize, false);", "new JsonTextWriter(sw)", "s.Serialize(jsonWriter, toSerialize);"),
        ("Sdk/Expressions/Sdk/Functions/ToJson.cs", "using Newtonsoft.Json;",
         "JsonConvert.ToString(key.ConvertToString())", "str = JsonConvert.ToString(value.Value);"),
    ]),
    ("syntax_rules", "json_member_key", [
        ("Sdk/Sdk.csproj", '<PackageReference Include="Newtonsoft.Json" Version="13.0.3" />'),
        ("Sdk/WorkflowParser/WorkflowFeatures.cs", "StrictJsonParsing = false,"),
        ("Sdk/Expressions/Sdk/Functions/FromJson.cs", "if (context.Options.StrictJsonParsing)",
         "var token = JToken.ReadFrom(jsonReader);", "return token.ToExpressionData();"),
        ("Sdk/Expressions/Data/JTokenExtensions.cs", "var subContext = new DictionaryExpressionData();",
         "foreach (var property in obj.Properties())",
         "subContext[property.Name] = ToExpressionData(property.Value, depth + 1, maxDepth);",
         "arrayContext.Add(ToExpressionData(element, depth + 1, maxDepth));"),
        ("Sdk/Expressions/Data/DictionaryExpressionData.cs",
         "new Dictionary<String, Int32>(StringComparer.OrdinalIgnoreCase)",
         "if (IndexLookup.TryGetValue(key, out var index))", "key = m_list[index].Key;",
         "m_list[index] = new DictionaryExpressionDataPair(key, value);", "Add(key, value);"),
        (f"{EXPRESSION_FUNCTIONS}/FromJson.cs", "var token = JToken.ReadFrom(jsonReader);",
         "return token.ToPipelineContextData();"),
        ("Sdk/DTPipelines/Pipelines/ContextData/JTokenExtensions.cs",
         "var subContext = new DictionaryContextData();", "foreach (var property in obj.Properties())",
         "subContext[property.Name] = ToPipelineContextData(property.Value, depth + 1, maxDepth);",
         "arrayContext.Add(ToPipelineContextData(element, depth + 1, maxDepth));"),
        ("Sdk/DTPipelines/Pipelines/ContextData/DictionaryContextData.cs",
         "new Dictionary<String, Int32>(StringComparer.OrdinalIgnoreCase)",
         "if (IndexLookup.TryGetValue(key, out var index))", "key = m_list[index].Key;",
         "m_list[index] = new DictionaryContextDataPair(key, value);", "Add(key, value);"),
    ]),
    ("syntax_rules", "identifier_byte", [
        (LEXER, "if (ExpressionUtility.IsLegalKeyword(str))"),
        (EXPRESSION_UTILITY, "var first = str[0];", "first >= 'a' && first <= 'z'",
         "first >= 'A' && first <= 'Z'", "first == '_'", "c >= 'a' && c <= 'z'",
         "c >= 'A' && c <= 'Z'", "c >= '0' && c <= '9'", "c == '_'", "c == '-'"),
    ]),
    ("syntax_rules", "expression_word", [
        (LEXER, "private Token ReadKeywordToken()", "m_lastToken.Kind == TokenKind.Dereference",
         "return CreateToken(TokenKind.PropertyName, str, startIndex);",
         "Char.IsWhiteSpace(m_expression[tempIndex])", "m_expression[tempIndex] == ExpressionConstants.StartGroup",
         "return CreateToken(TokenKind.Function, str, startIndex);",
         "return CreateToken(TokenKind.NamedValue, str, startIndex);"),
        (f"{EXPRESSIONS}/ExpressionConstants.cs", 'String Null = "null";', 'String True = "true";',
         'String False = "false";', 'String NaN = "NaN";', 'String Infinity = "Infinity";'),
    ]),
    ("syntax_rules", "expression_postfix", [
        (LEXER, "case TokenKind.StartIndex:", "case TokenKind.Dereference:", "case TokenKind.Wildcard:",
         "legal = CheckLastToken(TokenKind.StartIndex, TokenKind.Dereference);"),
    ]),
    ("syntax_rules", "expression_space", [
        (LEXER, "Char.IsWhiteSpace(m_expression[m_index])", "Char.IsWhiteSpace(m_expression[tempIndex])",
         "return char.IsWhiteSpace(c);"),
        (EXPRESSION_UTILITY, "str = str?.Trim() ?? String.Empty;"),
    ]),
    ("syntax_rules", "numeric_delimiter", [
        (LEXER, "c == '-' || c == '+' || (c >= '0' && c <= '9')",
         "!TestTokenBoundary(m_expression[m_index]) || m_expression[m_index] == '.'",
         "case ExpressionConstants.StartGroup:", "case ExpressionConstants.StartIndex:",
         "case ExpressionConstants.EndGroup:", "case ExpressionConstants.EndIndex:",
         "case ExpressionConstants.Separator:", "case ExpressionConstants.Dereference:",
         "case '!':", "case '>':", "case '<':", "case '=':", "case '&':", "case '|':",
         "var d = ExpressionUtility.ParseNumber(str);", "if (Double.IsNaN(d))"),
        (EXPRESSION_UTILITY, "NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint | NumberStyles.AllowExponent"),
    ]),
    ("syntax_rules", "radix_digit", [
        (EXPRESSION_UTILITY, "str[1] == 'x'", "str[1] == 'o'",
         "str.Skip(2).All(x => (x >= '0' && x <= '9') || (x >= 'a' && x <= 'f') || (x >= 'A' && x <= 'F'))",
         "Int32.TryParse(str.Substring(2), NumberStyles.AllowHexSpecifier",
         "str.Skip(2).All(x => x >= '0' && x <= '7')", "Convert.ToInt32(str.Substring(2), 8)"),
    ]),
    ("syntax_rules", "expression_length", [
        (f"{EXPRESSIONS}/ExpressionConstants.cs", "Int32 MaxLength = 21000;"),
        (f"{EXPRESSIONS}/ExpressionParser.cs", "if (Expression.Length > ExpressionConstants.MaxLength)",
         "ParseExceptionKind.ExceededMaxLength"),
    ]),
    ("syntax_rules", "expression_function expression_arity", [
        (f"{EXPRESSIONS}/ExpressionConstants.cs", "WellKnownFunctions.Add(name, new FunctionInfo<T>",
         "WellKnownFunctions = new Dictionary<String, IFunctionInfo>(StringComparer.OrdinalIgnoreCase)"),
        (f"{EXPRESSIONS}/ExpressionParser.cs", "ExpressionConstants.WellKnownFunctions.TryGetValue(name",
         "context.ExtensionFunctions.TryGetValue(name", "function.Parameters.Count < functionInfo.MinParameters",
         "function.Parameters.Count > functionInfo.MaxParameters", 'functionInfo.Name.Equals("case", StringComparison.OrdinalIgnoreCase)',
         "function.Parameters.Count % 2 == 0", "ParseExceptionKind.EvenParameters"),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateConstants.cs",
         'public const String HashFiles = "hashFiles";'),
        *((path, "ExpressionFunctions.Add(new FunctionInfo<") for path in STEP_EXECUTORS),
    ]),
    ("syntax_rules", "defer_arguments", [
        (f"{EXPRESSION_FUNCTIONS}/Case.cs", "Parameters[i].Evaluate(context)", "predicate.Kind != ValueKind.Boolean",
         "if ((Boolean)predicate.Value)", "Parameters[i + 1].Evaluate(context)",
         "Parameters[Parameters.Count - 1].Evaluate(context)"),
        (f"{EXPRESSION_FUNCTIONS}/Format.cs", "Parameters[0].Evaluate(context).ConvertToString()",
         "m_node.Parameters[argIndex + 1].Evaluate(m_context)"),
    ]),
    ("syntax_rules", "index_argument", [
        *((f"{sdk}/Sdk/Operators/Index.cs", "var left = Parameters[0].Evaluate(context);",
           "if (!left.TryGetCollectionInterface(out Object collection))",
           "return Parameters[1] is Wildcard ? new FilteredArray() : null;",
           "var index = new IndexHelper(context, Parameters[1]);",
           "m_result = parameter.Evaluate(context);") for sdk in (EXPRESSIONS, "Sdk/Expressions")),
    ]),
    ("syntax_rules", "second_argument", [
        (f"{EXPRESSION_FUNCTIONS}/Join.cs", "if (array.Count > 1)", "if (Parameters.Count > 1)",
         "Parameters[1].Evaluate(context)"),
        (f"{EXPRESSION_FUNCTIONS}/Contains.cs", "if (left.IsPrimitive)", "array.Count > 0)",
         "Parameters[1].Evaluate(context)"),
        *((f"{EXPRESSION_FUNCTIONS}/{name}.cs", "if (left.IsPrimitive)", "Parameters[1].Evaluate(context)")
          for name in ("StartsWith", "EndsWith")),
    ]),
    ("syntax_rules", "should_evaluate_right", [(f"{OPERATOR}/And.cs", "if (result.IsFalsy)"),
                                              (f"{OPERATOR}/Or.cs", "if (result.IsTruthy)")]),
    ("wire_rules", "job_telemetry_field job_telemetry_type", [
        (WORKER, "if (jobContext.Global.JobTelemetry.Count > 0)", "Type = x.Type.ToString()",
         "jobContext.Global.StepsTelemetry, jobContext.Global.JobTelemetry)"),
        ("Sdk/RSWebApi/Contracts/CompleteJobRequest.cs", 'Name = "telemetry", EmitDefaultValue = false'),
        ("Sdk/RSWebApi/Contracts/Telemetry.cs", 'Name = "message"', 'Name = "type"'),
        ("Sdk/DTWebApi/WebApi/JobEvent.cs", "public List<JobTelemetry> JobTelemetry"),
        ("Sdk/DTWebApi/WebApi/JobTelemetry.cs", "[DataMember(EmitDefaultValue = false)]",
         "public JobTelemetryType Type"),
        ("Sdk/DTWebApi/WebApi/JobTelemetryType.cs", "General = 0", "ActionCommand = 1", "ConnectivityCheck = 2"),
    ]),
    ("wire_rules", "oauth_token_body", [
        ("Sdk/WebApi/WebApi/OAuth/VssOAuthTokenHttpClient.cs", "if (IsValidTokenResponse(response))",
         "response.StatusCode == HttpStatusCode.OK || (response.StatusCode == HttpStatusCode.BadRequest && IsJsonResponse(response))",
         "response.Content.Headers.ContentLength.HasValue", "response.Content.Headers.ContentLength != 0",
         "if (HasContent(response)", 'String.Equals("application/json", response.Content.Headers.ContentType.MediaType, StringComparison.OrdinalIgnoreCase)'),
        ("Sdk/WebApi/WebApi/OAuth/VssOAuthTokenProvider.cs", "if (!String.IsNullOrEmpty(tokenResponse.AccessToken))"),
    ]),
    ("wire_rules", "refresh_body", [
        (RAW_CLIENT, "T data = await ReadContentAsAsync<T>(response, cancellationToken)",
         "return RawHttpClientResult<T>.Ok(data);", "Boolean isJson = IsJsonResponse(response);",
         "response.StatusCode != HttpStatusCode.NoContent", "response.RequestMessage?.Method != HttpMethod.Head",
         "!response.Content.Headers.ContentLength.HasValue", "response.Content.Headers.ContentLength != 0",
         'String.Compare("application/json", response.Content.Headers.ContentType.MediaType, StringComparison.OrdinalIgnoreCase)'),
        (BROKER_CLIENT, "SendAsync<TaskAgentMessage>(", "SendAsync<TaskAgentSession>(", "return result.Value;"),
        (BROKER_LISTENER, "message = await _brokerServer.GetRunnerMessageAsync(", "if (message == null)"),
        (CLIENT, "SendAsync<AgentJobRequestMessage>", "SendAsync<RenewJobResponse>", "await Send2Async("),
        (AGENT_CLIENT_BASE, "public virtual Task<string> RefreshRunnerConfigAsync(", 'new HttpMethod("POST")',
         'new Guid("13b5d709-74aa-470b-a8e9-bf9f3ded3f18")', "return SendAsync<string>("),
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "response.StatusCode != HttpStatusCode.NoContent",
         "response.RequestMessage?.Method != HttpMethod.Head", "!response.Content.Headers.ContentLength.HasValue",
         "response.Content.Headers.ContentLength != 0", "if (HasContent(response)",
         'String.Compare("application/json", response.Content.Headers.ContentType.MediaType, StringComparison.OrdinalIgnoreCase)',
         "return await HandleInvalidContentType<T>(response, mismatchContentType)", "return default(T);"),
    ]),
    ("wire_rules", "refresh_value", [
        (AGENT_CLIENT_BASE, "new ObjectContent<string>(encodedRunnerConfig, new VssJsonMediaTypeFormatter(true))",
         "return SendAsync<string>("),
        ("Sdk/WebApi/WebApi/VssHttpClientBase.cs", "typeof(IEnumerable).GetTypeInfo().IsAssignableFrom(typeof(T).GetTypeInfo())",
         "!typeof(Byte[]).GetTypeInfo().IsAssignableFrom(typeof(T).GetTypeInfo())",
         "!typeof(JObject).GetTypeInfo().IsAssignableFrom(typeof(T).GetTypeInfo())",
         "ReadJsonContentAsync<VssJsonCollectionWrapper<T>>(response, cancellationToken)", "return wrapper.Value;"),
        ("Sdk/WebApi/WebApi/VssJsonCollectionWrapper.cs", "public sealed class VssJsonCollectionWrapper<T>",
         "public T Value", "return (T)BaseValue;"),
        ("Runner.Listener/RunnerConfigUpdater.cs", "if (string.IsNullOrEmpty(refreshedEncodedConfig))",
         "Convert.FromBase64String(refreshedEncodedConfig)"),
    ]),
    ("wire_rules", "label_type", [
        ("Runner.Common/RunnerDotcomServer.cs", '{"labels", agent.Labels}', "StringUtil.ConvertToJson(bodyObject)"),
        ("Runner.Sdk/Util/StringUtil.cs", "new VssJsonMediaTypeFormatter().SerializerSettings",
         "JsonConvert.SerializeObject(obj, formatting, s_serializerSettings.Value)"),
        (AGENT_CLIENT_BASE, "Task<TaskAgent> AddAgentAsync(", "Task<TaskAgent> ReplaceAgentAsync(",
         "new ObjectContent<TaskAgent>(agent, new VssJsonMediaTypeFormatter(true))"),
        (VSS_FORMATTER, "this(bypassSafeArrayWrapping, false, false)", "if (!enumsAsNumbers)",
         "new StringEnumConverter { NamingStrategy = new CamelCaseNamingStrategy() }"),
        (f"{AGENT_MESSAGES}/AgentLabel.cs", "public int Id", "public string Name", "public LabelType Type"),
        (f"{AGENT_MESSAGES}/LabelType.cs", "System = 0", "User = 1"),
    ]),
    ("wire_rules", "user_label", [
        ("Runner.Listener/CommandSettings.cs", "public ISet<string> GetLabels()",
         "labels.Split(',').Where(x => !string.IsNullOrEmpty(x)).ToHashSet<string>(StringComparer.OrdinalIgnoreCase)"),
        ("Runner.Listener/Configuration/Validators.cs", "public static bool LabelsValidator(string labels)",
         "labelSet.Any(x => x.Length > 256)"),
        (f"{AGENT_MESSAGES}/TaskAgent.cs", "m_labels = new HashSet<AgentLabel>()"),
        ("Runner.Listener/Configuration/ConfigurationManager.cs",
         'agent.Labels.Add(new AgentLabel("self-hosted", LabelType.System))',
         "foreach (var userLabel in userLabels)", "agent.Labels.Add(new AgentLabel(userLabel, LabelType.User))"),
    ]),
    ("wire_rules", "legacy_result", [
        ("Sdk/DTWebApi/WebApi/JobEvent.cs", 'public const String JobCompleted = "JobCompleted";',
         "public IDictionary<String, VariableValue> Outputs"),
        ("Sdk/DTWebApi/WebApi/VariableValue.cs", "[DataMember(EmitDefaultValue = false)]\n        public Boolean IsSecret"),
        (DISPATCH, "runnerServer.FinishAgentRequestAsync(poolId, message.RequestId, lockToken, DateTime.UtcNow, result,"),
        (TASK_RESULT, "public enum TaskResult"),
        (AGENT_CLIENT, "FinishAgentRequestAsync(", "Result = result,", "FinishTime = finishTime,",
         "UpdateAgentRequestAsync(poolId, requestId, lockToken, request,"),
        (AGENT_CLIENT_BASE, 'new HttpMethod("PATCH")', 'new Guid("fc825784-c92a-4299-9221-998a02d1b54f")',
         "new ObjectContent<TaskAgentJobRequest>(request, new VssJsonMediaTypeFormatter(true))",
         'queryParams.Add("lockToken", lockToken.ToString())'),
        (f"{AGENT_MESSAGES}/TaskAgentJobRequest.cs", "public TaskResult? Result", "public IDictionary<String, String> Data",
         "m_requestAgentData = new Dictionary<String, String>(StringComparer.OrdinalIgnoreCase)", "return m_requestAgentData"),
        (VSS_FORMATTER, "this(bypassSafeArrayWrapping, false, false)", "if (!enumsAsNumbers)",
         "new StringEnumConverter { NamingStrategy = new CamelCaseNamingStrategy() }",
         "return new VssCamelCasePropertyNamesContractResolver()"),
        ("Sdk/WebApi/WebApi/VssCamelCasePropertyNamesContractResolver.cs", "contract.DictionaryKeyResolver = (name) => name"),
    ]),
    ("wire_rules", "legacy_renewal_id", [
        (DISPATCH, 'systemConnection.Authorization.Parameters.TryGetValue("AccessToken", out var accessToken)',
         'var claims = jwt.ExtractClaims()', 'claims.FirstOrDefault(x => string.Equals(x.Type, "orch_id", StringComparison.OrdinalIgnoreCase))',
         'if (string.IsNullOrEmpty(orchestrationId))', 'claims.FirstOrDefault(x => string.Equals(x.Type, "orchid", StringComparison.OrdinalIgnoreCase))',
         'Guid lockToken = Guid.Empty', 'runnerServer.RenewAgentRequestAsync(poolId, requestId, lockToken, orchestrationId, token)'),
        ("Sdk/WebApi/WebApi/Jwt/JsonWebTokenUtilities.cs", "return TranslateFromJwtClaims(token.Payload)",
         "ret.Add(new Claim(claimName, claim.Value.ToString()))"),
        (AGENT_CLIENT, 'if (!string.IsNullOrEmpty(orchestrationId))', 'additionalHeaders["X-VSS-OrchestrationId"] = orchestrationId',
         'queryParams.Add("lockToken", lockToken.ToString())', "LockedUntil = expiresOn,"),
    ]),
    ("wire_rules", "broker_error deprecated_access", [
        (BROKER_CLIENT, 'error?.Source == "actions-broker-listener"', "case BrokerErrorKind.RunnerVersionTooOld:",
         "throw new AccessDeniedException(brokerError.Message)", "ErrorCode = 1", "case BrokerErrorKind.AcknowledgeJobNotFound:"),
        (BROKER_KINDS, "public class BrokerErrorKind"),
        (LEGACY, "catch (AccessDeniedException e) when (e.ErrorCode == 1 && !HostContext.AllowAuthMigration)"),
        (f"{AGENT_MESSAGES}/Exceptions.cs", "public class AccessDeniedException : SecurityException"),
    ]),
    ("wire_rules", "poll_auth_challenge", [
        ("Sdk/Common/Common/RawHttpMessageHandler.cs", "responseWrapper.StatusCode == HttpStatusCode.Unauthorized",
         "new VssUnauthorizedException(message)"),
        ("Sdk/Common/Common/VssHttpMessageHandler.cs", "this.Credentials.IsAuthenticationChallenge(responseWrapper)",
         "new VssUnauthorizedException(message)"),
        ("Sdk/Common/Common/Authentication/FederatedCredential.cs", "webResponse.StatusCode == HttpStatusCode.Redirect",
         "webResponse.Headers.GetValues(HttpHeaders.TfsFedAuthRealm).Any()", "webResponse.StatusCode == HttpStatusCode.Unauthorized"),
        ("Sdk/Common/Common/Utility/HttpHeaders.cs", 'TfsFedAuthRealm = "X-TFS-FedAuthRealm";'),
    ]),
    ("wire_rules", "oauth_poll_challenge", [
        ("Runner.Listener/Configuration/OAuthCredential.cs", "new VssOAuthCredential(",
         "VssOAuthGrant.ClientCredentials, clientCredential"),
        ("Sdk/Common/Common/Authentication/VssCredentials.cs", "isChallenge = m_federatedCredential.IsAuthenticationChallenge(webResponse);"),
        ("Sdk/WebApi/WebApi/OAuth/VssOAuthCredential.cs", "public override Boolean IsAuthenticationChallenge(",
         "webResponse.StatusCode == HttpStatusCode.Found", "webResponse.StatusCode == HttpStatusCode.Unauthorized",
         'GetValues(Common.Internal.HttpHeaders.WwwAuthenticate).Any(x => x.IndexOf("Bearer", StringComparison.OrdinalIgnoreCase) >= 0)'),
    ]),
    ("wire_rules", "legacy_poll_retry broker_poll_retry", [
        (BROKER_CLIENT, "case BrokerErrorKind.RunnerNotFound:", "case BrokerErrorKind.RunnerVersionTooOld:",
         "case BrokerErrorKind.HostedRunnerDeprovisioned:", "case BrokerErrorKind.RunnerSessionInvalid:",
         'throw new Exception($"Failed to get job message.'),
        *((listener, "private bool IsGetNextMessageExceptionRetriable(Exception ex)",
           "ex is TaskAgentNotFoundException", "ex is TaskAgentPoolNotFoundException",
           "ex is TaskAgentSessionExpiredException", "ex is AccessDeniedException",
           "ex is RunnerNotFoundException", "ex is VssUnauthorizedException",
           "catch (TaskAgentAccessTokenExpiredException)", "catch (HostedRunnerDeprovisionedException)")
          for listener in (LEGACY, BROKER_LISTENER)),
    ]),
    ("wire_rules", "legacy_poll_recovery poll_session_recovery", [
        (SETTINGS, "public bool SkipSessionRecover { get; set; }"),
        (BROKER_CLIENT, "case BrokerErrorKind.RunnerSessionInvalid:",
         "throw new TaskAgentSessionExpiredException(brokerError.Message);"),
        *((listener, "ex is TaskAgentSessionExpiredException &&",
           "!_settings.SkipSessionRecover && (await CreateSessionAsync(token) == CreateSessionResult.Success)",
           "!IsGetNextMessageExceptionRetriable(ex)")
          for listener in (LEGACY, BROKER_LISTENER)),
    ]),
    ("wire_rules", "poll_retry_action poll_retry_delay_ms poll_response_resets_errors legacy_empty_poll_delay", [
        (BROKER_LISTENER, "var maxRetryCount = 10;", "else if (continuousError >= maxRetryCount)",
         "message = await _brokerServer.GetRunnerMessageAsync(", "if (message == null)", "return message;"),
        (LEGACY, "continuousError = 0;", "continuousEmptyMessage++;", "if (continuousEmptyMessage > 50)",
         "if (heartbeat.Elapsed > TimeSpan.FromMinutes(30))", "continuousEmptyMessage = 0;"),
        *((listener, "continuousError++;", "if (continuousError <= 5)",
           "BackoffTimerHelper.GetRandomBackoff(TimeSpan.FromSeconds(15), TimeSpan.FromSeconds(30),",
           "BackoffTimerHelper.GetRandomBackoff(TimeSpan.FromSeconds(30), TimeSpan.FromSeconds(60),")
          for listener in (LEGACY, BROKER_LISTENER)),
        ("Sdk/Common/Common/Utility/BackoffTimerHelper.cs",
         "random.Next((Int32)minBackoff.TotalMilliseconds, (Int32)maxBackoff.TotalMilliseconds)"),
    ]),
    ("wire_rules", "log_threshold log_append", [
        ("Runner.Common/Logging.cs", "PageSize = 8 * 1024 * 1024", "BlockSize = 2 * 1024 * 1024",
         'DateTime.UtcNow.ToString("O")', "_pageWriter.WriteLine(line)", "_resultsBlockWriter.WriteLine(line)",
         "Encoding.UTF8.GetByteCount(line)", "_byteCount += bytes", "_blockByteCount += bytes",
         "if (_byteCount >= PageSize)", "if (_blockByteCount >= BlockSize)",
         "_byteCount = 0", "_blockByteCount = 0", "EndBlock(true)", "EndBlock(false)", "totalLines: _totalLines"),
        (RESULTS_CLIENT, "if (firstBlock && finalize)", "UploadAppendFileAsync", "if (finalize)"),
    ]),
    ("wire_rules", "results_failure results_enabled", [
        (WORKER, "if (MessageUtil.IsRunServiceJob(message.MessageType))",
         "_jobServerQueue.Start(message, resultsServiceOnly: true);", "_jobServerQueue.Start(message);"),
        ("Runner.Common/JobServerQueue.cs", "_resultsServiceOnly = resultsServiceOnly;",
         "private int _resultsServiceExceptionsCount = 0;", "if (!_resultsClientInitiated)",
         "if (_resultsClientInitiated)", "_resultsServiceExceptionsCount++;"),
    ]),
    ("wire_rules", "results_order results_ack", [
        (RESULTS_CLIENT, "m_changeIdCounter = 1;", "private int m_changeIdCounter;",
         "stepRecords.GroupBy(r => r.ParentId)", "Steps = sg.Select(ConvertTimelineRecordToStep)",
         "ChangeOrder = m_changeIdCounter++,", "ReadJsonContentAsync<CreateMetadataResponse>",
         "if (!jsonResponse.Ok)"),
        ("Runner.Common/ResultsServer.cs", "new RawHttpMessageHandler(new NoOpCredentials(null), settings)"),
        ("Sdk/Common/Common/RawHttpMessageHandler.cs", "this.Credentials is NoOpCredentials ? 0 : m_maxAuthRetries",
         "responseWrapper.StatusCode == HttpStatusCode.Unauthorized", "throw unauthorizedException;"),
    ]),
    ("wire_rules", "results_status results_conclusion", [
        (RESULTS_CLIENT, "ConvertStateToStatus(r.State.GetValueOrDefault())", "ConvertResultToConclusion(r.Result)",
         "return Status.StatusUnknown;", "return Conclusion.ConclusionUnknown;"),
        (RESULTS_CONTRACTS, "StatusUnknown = 0", "ConclusionUnknown = 0"),
        (f"{AGENT_MESSAGES}/TimelineRecordState.cs", "public enum TimelineRecordState", "Pending,"),
    ]),
    ("wire_rules", "inline_message run_service_message", [
        (RUNNER, "JobRequestMessageTypes.PipelineAgentJobRequest, StringComparison.OrdinalIgnoreCase",
         "MessageUtil.IsRunServiceJob(message.MessageType)", "messageRef.RunnerRequestId, messageRef.BillingOwnerId"),
        (f"{AGENT_MESSAGES}/JobRequestMessageTypes.cs", 'PipelineAgentJobRequest = "PipelineAgentJobRequest"',
         'RunnerJobRequest = "RunnerJobRequest"'),
        ("Runner.Common/Util/MessageUtil.cs", "JobRequestMessageTypes.RunnerJobRequest, StringComparison.OrdinalIgnoreCase"),
        (DISPATCH, "_isRunServiceJob = MessageUtil.IsRunServiceJob(jobRequestMessage.MessageType)"),
        (WORKER, "MessageUtil.IsRunServiceJob(message.MessageType)", "resultsServiceOnly: true",
         "billingOwnerId: message.BillingOwnerId"),
        (EXECUTION, "Global.Variables.Set(Constants.Variables.System.JobRequestType, message.MessageType)"),
        ("Runner.Worker/ActionManager.cs", "MessageUtil.IsRunServiceJob(executionContext.Global.Variables.Get(",
         "launchServer.ResolveActionsDownloadInfoAsync(", "jobServer.ResolveActionDownloadInfoAsync("),
    ]),
    ("wire_rules", "control_message", [
        (LEGACY, "message.MessageType == BrokerMigrationMessage.MessageType"),
        (RUNNER, "string.Equals(message.MessageType, TaskAgentMessageTypes.ForceTokenRefresh))",
         "string.Equals(message.MessageType, RunnerRefreshConfigMessage.MessageType))"),
        (f"{AGENT_MESSAGES}/BrokerMigrationMessage.cs", 'MessageType = "BrokerMigration"'),
        (f"{AGENT_MESSAGES}/TaskAgentMessageTypes.cs", 'ForceTokenRefresh = "ForceTokenRefresh"'),
        (f"{AGENT_MESSAGES}/RunnerRefreshConfigMessage.cs", 'MessageType = "RunnerRefreshConfig"'),
    ]),
    ("wire_rules", "session_description", [
        *((listener, "OSDescription = RuntimeInformation.OSDescription,",
           'Environment.MachineName ?? "RUNNER"', "(PID: {currentProcess.Id})") for listener in (LEGACY, BROKER_LISTENER)),
        ("Runner.Listener/Configuration/ConfigurationManager.cs", "agent.OSDescription = RuntimeInformation.OSDescription;"),
    ]),
    ("wire_rules", "session_delete_target", [
        *((listener, "_session != null && _session.SessionId != Guid.Empty", "if (!_accessTokenRevoked)")
          for listener in (LEGACY, BROKER_LISTENER)),
        (LEGACY, "catch (TaskAgentAccessTokenExpiredException)", "_accessTokenRevoked = true;"),
        (BROKER_CLIENT, 'new HttpMethod("DELETE")', "if (result.IsSuccess)", "Failed to delete broker session"),
        (AGENT_CLIENT_BASE, "public virtual async Task DeleteAgentSessionAsync("),
    ]),
    ("wire_rules", "message_delete_target", [
        (LEGACY, "message != null && _session.SessionId != Guid.Empty", "_lastMessageId = message.MessageId;",
         "await _runnerServer.DeleteAgentMessageAsync("),
        (RUNNER, "await _listener.DeleteMessageAsync(message);", "Catch exception during delete message"),
    ]),
    ("wire_rules", "shutdown_message session_cleanup", [
        (SHUTDOWN, 'MessageType = "RunnerShutdown"'),
        (RUNNER, "Pipelines.HostedRunnerShutdownMessage.MessageType, StringComparison.OrdinalIgnoreCase",
         "skipMessageDeletion = true;", "skipSessionDeletion = true;", "await jobDispatcher.ShutdownAsync();",
         "if (!skipSessionDeletion)", "await _listener.DeleteSessionAsync();", "catch (Exception ex) when (runOnce)",
         "return Constants.Runner.ReturnCode.RunOnceRunnerUpdating;", "return Constants.Runner.ReturnCode.RunnerUpdating;"),
        (DISPATCH, "await EnsureDispatchFinished(currentDispatch, cancelRunningJob: true);"),
    ]),
    ("wire_rules", "legacy_payload", [(LEGACY, "_session.EncryptionKey.Value.Length == 0", "message.IV.Length == 0")]),
    ("workflow_rules", "background_match control_targets", [
        (JOB_EXTENSION, "contextNameToExternalId = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)",
         "contextNameToExternalId[actionStep.Action.ContextName] = externalId", "coveredBackgroundIds.Add(id)",
         "if (cf.StepIds != null && cf.StepIds.Length > 0)", ".Where(id => contextNameToExternalId.ContainsKey(id))",
         "backgroundStepExternalIds.Count > 0 ? backgroundStepExternalIds.ToArray() : null",
         ".Where(kvp => !coveredBackgroundIds.Contains(kvp.Key))"),
        (BACKGROUND, "CancellationTokenSource Cts)> _backgroundSteps = new()", "_backgroundSteps[stepId] =",
         "_backgroundSteps.TryGetValue(stepId, out var entry)", "_completedStepIds.Add(id)"),
        (EXECUTION, "child._record.ParallelGroupId = parallelGroupId", "BackgroundControlStepIds = _record.BackgroundControlStepIds"),
        ("Sdk/WebApi/WebApi/ResultsHttpClient.cs", "step.ParallelGroupId = r.ParallelGroupId"),
    ]),
    ("workflow_rules", "control_label", [
        (JOB_EXTENSION, "ctrl.DisplayNameToken as GitHub.DistributedTask.ObjectTemplating.Tokens.StringToken",
         "?? step.DisplayName ?? step.Name ?? ctrl.ControlType"),
    ]),
    ("workflow_rules", "background_limit", [
        (JOB_EXTENSION, 'Variables.GetInt("system.runner.maxbackgroundsteps")',
         "(maxBgSteps.HasValue && maxBgSteps.Value > 0) ? maxBgSteps.Value : 10"),
        (BACKGROUND, "DefaultMaxBackgroundSteps = 10", "new SemaphoreSlim(max)"),
    ]),
    ("workflow_rules", "background_merge control_status background_rollup", [
        (BACKGROUND, "stepContext.Result = CompleteWaitedSteps(ids)", "await CancelStepsAsync(controlFlow.StepIds)",
         "await _backgroundSlotSemaphore.WaitAsync(bgCts.Token)", "await Task.WhenAll(cancelledSteps.Select(s => s.Task))",
         "CompleteWaitedSteps(cancelStepIds)", "stepContext.Result = TaskResult.Succeeded",
         "_explicitlyCanceledStepIds.Contains(stepId)", "step.ExecutionContext.Result.Value == TaskResult.Canceled",
         "entry.Step.ExecutionContext.FlushDeferredOutputs()", "entry.Step.ExecutionContext.FlushDeferredEnvironment()",
         "entry.Step.ExecutionContext.FlushDeferredOutcomeConclusion()"),
        ("Runner.Common/Util/TaskResultUtil.cs", "currentResult > TaskResult.Failed", "comingResult >= currentResult"),
        ("Runner.Worker/StepsRunner.cs", "WaitForUnwaitedStepsAsync(jobContext.CancellationToken)",
         "MergeTaskResults(jobContext.Result, backgroundResult)"),
    ]),
    ("workflow_rules", "environment_entry", [("Runner.Worker/FileCommandManager.cs", '"NODE_OPTIONS"')]),
    ("workflow_rules", "job_hook_plan", HOOK_ORDER),
    ("workflow_rules", "workflow_inputs", [
        (JOB_EXTENSION, 'message.Variables.TryGetValue("system.workflowFileFullPath"', 'workflowFileFullPath.Value',
         'message.ContextData.TryGetValue("inputs"', 'pipelineContextData.AssertDictionary("inputs")'),
        ("Sdk/DTPipelines/Pipelines/ContextData/PipelineContextDataExtensions.cs",
         "public static DictionaryContextData AssertDictionary(", "if (value is DictionaryContextData dictionary)"),
        (CONTEXT, "internal const Int32 Dictionary = 2;", "internal const Int32 CaseSensitiveDictionary = 5;"),
        ("Sdk/DTPipelines/Pipelines/AgentJobRequestMessage.cs", "[JsonConstructor]",
         "public IDictionary<String, PipelineContextData> ContextData", "private IDictionary<String, VariableValue> m_variables;"),
    ]),
    ("workflow_rules", "webhook_format", [
        (EXECUTION, "if (githubContext.TryGetValue(name, out var value))", "if (value is StringContextData)",
         "return value as StringContextData;", "return value.ToJToken().ToString(Formatting.Indented);"),
    ]),
    ("workflow_rules", "action_identity", [
        (ACTION, "ExecutionContext.WriteWebhookPayload();", 'ExecutionContext.SetGitHubContext("action_repository",',
         'ExecutionContext.SetGitHubContext("action_ref",', "EvaluateStepInputs(stepHost)"),
        (EXECUTION, "githubContext[name] = new StringContextData(value);"),
        ("Sdk/DTPipelines/Pipelines/ContextData/StringContextData.cs", "if (m_value == null)", "m_value = String.Empty;"),
        (BACKGROUND, 'step.ExecutionContext.ExpressionValues["github"] = sharedGitHub.ShallowCopy();'),
    ]),
    ("workflow_rules", "deferred_environment_key", [
        (EXECUTION, "Global.EnvironmentVariables = new Dictionary<string, string>(VarUtil.EnvironmentVariableKeyComparer);",
         "foreach (var kvp in DeferredEnvironmentVariables)", "Global.EnvironmentVariables[kvp.Key] = kvp.Value;"),
        ("Runner.Common/Util/VarUtil.cs", "EnvironmentVariableKeyComparer"),
        ("Runner.Worker/FileCommandManager.cs", "if (context.DeferredEnvironmentVariables != null)",
         "context.DeferredEnvironmentVariables[name] = value;", "context.Global.EnvironmentVariables[name] = value;"),
        (BACKGROUND, "entry.Step.ExecutionContext.FlushDeferredEnvironment();"),
    ]),
    ("workflow_rules", "select_node_runtime", [
        (MANIFEST, 'string.Equals(usingToken.Value, "node20", StringComparison.OrdinalIgnoreCase)'),
        (LEGACY_MANIFEST, 'string.Equals(usingToken.Value, "node20", StringComparison.OrdinalIgnoreCase)'),
        ("Runner.Worker/Handlers/HandlerFactory.cs", 'nodeData.NodeVersion = "node24";'),
        ("Runner.Common/Util/NodeUtil.cs", 'BuiltInNodeVersions = new(new[] { "node24" })', 'return "node24";'),
        ("Runner.Worker/Handlers/StepHost.cs", "return Task.FromResult(preferredVersion);",
         'var nodeExternal = $"{preferredVersion}_alpine";'),
    ]),
    ("workflow_rules", "command_input input_flag", [
        ("Runner.Listener/CommandSettings.cs", 'string envPrefix = "ACTIONS_RUNNER_INPUT_";',
         "fullKey.StartsWith(envPrefix, StringComparison.OrdinalIgnoreCase)",
         "string val = (entry.Value as string ?? string.Empty).Trim();",
         "if (!string.IsNullOrEmpty(val))", "_envArgs[name] = val;",
         "Environment.SetEnvironmentVariable(fullKey, null);", "if (!_parser.Args.TryGetValue(name, out result))",
         "bool result = _parser.Flags.Contains(name);", "if (!bool.TryParse(envStr, out result))",
         "public bool RunOnce => TestFlag(Constants.Runner.CommandLine.Flags.Once);"),
    ]),
    ("workflow_rules", "mask_hint_kind mask_source_action", [
        ("Sdk/DTPipelines/Pipelines/AgentJobRequestMessage.cs", '[DataMember(Name = "Mask", EmitDefaultValue = false)]'),
        ("Sdk/DTWebApi/WebApi/MaskHint.cs", "public MaskType Type", "public String Value"),
        ("Sdk/DTWebApi/WebApi/MaskType.cs", "Variable = 1", "Regex = 2"),
        ("Runner.Worker/Worker.cs", "if (maskHint.Type == MaskType.Regex)",
         "HostContext.SecretMasker.AddRegex(maskHint.Value);", "HostContext.SecretMasker.AddValue(maskHint.Value);"),
        ("Sdk/DTLogging/Logging/SecretMasker.cs", "if (String.IsNullOrEmpty(pattern))",
         "if (String.IsNullOrEmpty(value))", "m_regexSecrets.Add(new RegexSecret(pattern));"),
    ]),
    ("workflow_rules", "boolean_text", [
        ("Runner.Worker/Variables.cs", "public bool? GetBoolean(string name)", "if (bool.TryParse(Get(name), out val))",
         "public bool? Step_Debug => GetBoolean(Constants.Variables.Actions.StepDebug);"),
        ("Runner.Common/Constants.cs", 'StepDebug = "ACTIONS_STEP_DEBUG";'),
        ("Runner.Worker/ExecutionContext.cs", "Global.WriteDebug = Global.Variables.Step_Debug ?? false;"),
        ("Runner.Worker/ActionCommandManager.cs", 'GetBoolean("DistributedTask.EnhancedAnnotations")',
         'GetBoolean("DistributedTask.DeprecateStepOutputCommands")'),
        (NODE_HANDLER, 'GetBoolean("actions_uses_cache_service_v2")',
         "GetBoolean(Constants.Runner.Features.SetOrchestrationIdEnvForActions)"),
        ("Runner.Worker/CreateArtifactsFileCommand.cs", "GetBoolean(Constants.Runner.Features.AllowArtifactsFile)"),
        ("Sdk/DTPipelines/Pipelines/Step.cs", "[DefaultValue(true)]", "public Boolean Enabled"),
        ("Sdk/DTPipelines/Pipelines/ActionStep.cs", "public bool Background"),
        ("Sdk/DTWebApi/WebApi/VariableValue.cs", "public Boolean IsSecret"),
        ("Runner.Worker/Worker.cs", "variable.Value.IsSecret", "HostContext.SecretMasker.AddValue(value)"),
    ]),
    ("workflow_rules", "tool_directory_action", [
        ("Runner.Common/HostContext.cs", "case WellKnownDirectory.Tools:"),
        ("Runner.Common/Constants.cs", 'ToolsDirectory = "agent.ToolsDirectory";', 'ToolDirectory = "_tool";'),
    ]),
    ("workflow_rules", "runner_fields", [
        (EXECUTION, 'ExpressionValues["runner"] = new RunnerContext();',
         'Global.WriteDebug = Global.Variables.Step_Debug ?? false;'),
        (WORKER, 'jobContext.SetRunnerContext("os", VarUtil.OS);',
         'jobContext.SetRunnerContext("arch", VarUtil.OSArchitecture);',
         'jobContext.SetRunnerContext("name", _runnerSettings.AgentName);'),
        ("Runner.Worker/Variables.cs", "Step_Debug => GetBoolean(Constants.Variables.Actions.StepDebug);",
         "val = variable.Value;", "Value = value ?? string.Empty;"),
        ("Runner.Common/Constants.cs", 'StepDebug = "ACTIONS_STEP_DEBUG";'),
        ("Sdk/DTWebApi/WebApi/WellKnownDistributedTaskVariables.cs", 'RunnerEnvironment = "system.runnerEnvironment";'),
        ("Runner.Worker/TempDirectoryManager.cs", 'jobContext.SetRunnerContext("temp", _tempDirectory);'),
        (JOB_EXTENSION, 'context.SetRunnerContext("workspace", Path.Combine(_workDirectory, trackingConfig.PipelineDirectory));'),
        ("Runner.Worker/RunnerContext.cs", 'RUNNER_{data.Key.ToUpperInvariant()}', 'data.Value as StringContextData'),
    ]),
    ("workflow_rules", "run_layer keep_default", [
        (JOB_EXTENSION, 'context.Global.JobDefaults["run"] = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);',
         'var defaultsRun = defaults.First(x => string.Equals(x.Key.AssertString("defaults key").Value, "run", StringComparison.OrdinalIgnoreCase));',
         'if (!string.IsNullOrEmpty(pair.Value))', 'context.Global.JobDefaults["run"][pair.Key] = pair.Value;'),
        ("Sdk/DTPipelines/Pipelines/ObjectTemplating/PipelineTemplateEvaluator.cs", 'result = new Dictionary<String, String>(StringComparer.OrdinalIgnoreCase);',
         'result[key.Value] = value.Value;'),
    ]),
    ("workflow_rules", "script_default script_label", [
        ("Runner.Worker/Handlers/ScriptHandler.cs", 'if (!Inputs.TryGetValue("workingDirectory", out workingDirectory))',
         'if (!Inputs.TryGetValue("shell", out shell) || string.IsNullOrEmpty(shell))',
         'string.IsNullOrEmpty(ExecutionContext.ScopeName)', 'shellCommand = "sh";',
         'commandPath = WhichUtil.Which("bash", false, Trace, prependPath) ?? WhichUtil.Which("sh", true, Trace, prependPath);',
         'ExecutionContext.StepTelemetry.Action = shellCommand;'),
    ]),
    ("workflow_rules", "builtin_script_arguments", [
        (SHELL, '["bash"] = "--noprofile --norc -e -o pipefail {0}"', '["sh"] = "-e {0}"', '["python"] = "{0}"'),
        ("Runner.Worker/Handlers/ScriptHandler.cs", 'GetScriptArgumentsFormat("sh")'),
    ]),
    ("workflow_rules", "hook_shell_kind", [("Runner.Common/HostContext.cs", "GetDefaultShellForScript(")]),
    ("stream_rules", "console_admit console_clip", [
        (EXECUTION, 'HostContext.SecretMasker.MaskSecrets($"{tag}{message}")',
         "totalLines = _logger.TotalLines + 1;", "_jobServerQueue.QueueWebConsoleLine(_record.Id, msg, totalLines);"),
        ("Runner.Common/JobServerQueue.cs", "private const int _webConsoleLineQueueSizeLimit = 1024;",
         "!string.IsNullOrEmpty(line) && _webConsoleLineQueue.Count < _webConsoleLineQueueSizeLimit",
         "if (line.Length > 1024)", 'line = $"{line.Substring(0, 1024)}...";'),
    ]),
    ("stream_rules", "console_take console_batch", [
        ("Runner.Common/JobServerQueue.cs", "while (_webConsoleLineQueue.TryDequeue(out lineInfo))",
         "linesCounter++;", "if (!runOnce && linesCounter > 500)", "foreach (var stepRecordId in stepRecordIds)",
         "if (currentBatch.Count >= 100)", "if (runOnce && batchedLines.Count > 2)",
         "batchedLines = batchedLines.TakeLast(2).ToList();", "batch[0].LineNumber"),
    ]),
    ("stream_rules", "console_rest", [
        ("Runner.Common/JobServerQueue.cs", "_jobTimelineRecordId = jobRequest.JobId;",
         "_jobTimelineId = jobRequest.Timeline.Id;", "if (_resultsServiceOnly)",
         "_resultsServer.AppendLiveConsoleFeedAsync(", "_jobServer.AppendTimelineRecordFeedAsync("),
        ("Runner.Common/JobServer.cs", "var pushedLinesViaWebsocket = false;",
         "if (!pushedLinesViaWebsocket && !cancellationToken.IsCancellationRequested)"),
        ("Sdk/DTGenerated/Generated/TaskHttpClientBase.cs", "public virtual async Task AppendTimelineRecordFeedAsync("),
        (f"{AGENT_MESSAGES}/TimelineRecordFeedLinesWrapper.cs",
         "this.StepId = stepId;", "this.Value = lines.ToList();", "this.Count = lines.Count;", "this.StartLine = startLine;"),
    ]),
    ("stream_rules", "console_retire", [
        ("Runner.Common/JobServer.cs", "_minWebsocketFailurePercentageAllowed = 50;",
         "_minWebsocketBatchedLinesCountToConsider = 5;", "totalBatchedLinesAttemptedByWebsocket++;",
         "failedAttemptsToPostBatchedLinesByWebsocket++;",
         "totalBatchedLinesAttemptedByWebsocket > _minWebsocketBatchedLinesCountToConsider",
         "failedAttemptsToPostBatchedLinesByWebsocket * 100 / totalBatchedLinesAttemptedByWebsocket > _minWebsocketFailurePercentageAllowed"),
    ]),
    ("stream_rules", "console_scheme", [
        ("Runner.Common/JobServer.cs", 'feedStreamUrl.Replace("https://", "wss://").Replace("http://", "ws://")'),
    ]),
    ("workflow_rules", "kind_matches", [
        ("Sdk/DTPipelines/Pipelines/StepConverter.cs", "stepTypeValue.Type == JTokenType.Integer",
         "Enum.TryParse((String)stepTypeValue, true, out stepType)", "case StepType.Action:", "case StepType.BackgroundStepControl:"),
        ("Sdk/DTPipelines/Pipelines/ActionStepDefinitionReferenceConverter.cs", "actionTypeValue.Type == JTokenType.Integer",
         "Enum.TryParse((String)actionTypeValue, true, out actionType)", "case ActionSourceType.Repository:",
         "case ActionSourceType.ContainerRegistry:", "case ActionSourceType.Script:"),
    ]),
]

# The following are implementation-level guarantees. For example the C# SDK
# uses a JSON library and its own HTTP stack, while this runner checks bytes.
LOCAL = {
    "archive_rules": "member_kind_allowed action_member link_anchor is_parent_component size_within_limit",
    "boundary": ("c_text environment_name config_octet endpoint_text push_argument valid_port decimal_id flag_word "
                 "loopback_ipv4 loopback_host"),
    "child_rules": "node_start_pending",
    "command_rules": "lf_line_end mask_range_valid mask_point_valid",
    "container_rules": "valid_host_path valid_environment_name absolute_script_path job_path_allowed",
    "manifest_rules": "mapping_offset",
    "outcome_rules": "public_diagnostic",
    "policy": "http_status successful timeout_seconds can_start may_terminate",
    "record_rules": "guid hex_field text_field",
    "stream_rules": "record_tag record_source line_fits frame_fits complete_prefix node_argv",
    "syntax_rules": "hex_digit hex_quad surrogate_pair depth_exceeded",
    "wire_rules": "poll_http_action results_pair",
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


def check_exception_names(contracts, decoder, original, kinds):
    """Recover names from declarations and the exact v14 attribute cache."""
    for source, names in kinds.items():
        upstream = original[source]
        namespace = re.search(r"^namespace ([\w.]+)", upstream, re.M)
        require(namespace is not None, f"Review SDK namespace in {source}")
        aliases = dict(re.findall(r'\[ExceptionMapping\("0\.0", "3\.0", "(\w+)", "([^"]+)"\)\]', upstream))
        for name in names:
            require(re.search(rf"\bclass {name}\b", upstream), f"Review exception {name}")
            full = bytes_literal(f"{namespace[1]}.{name}".lower())
            entry = re.search(rf"text_eq name {re.escape(full)}\) (\d+)\b", contracts)
            require(entry and f"eqb kind {entry[1]}) {bytes_literal(name)}" in contracts,
                    f"Review resolved exception name for {name}")
            registered = re.findall(rf'"([^"]*\.{name}, [^"]*Version=14[^"]*)"', decoder)
            require(registered == ([aliases[name]] if name in aliases else []),
                    f"Review v14 exception mapping for {name}")


def completion_catches(source, counter, terminal_actions):
    """Read the typed exceptions and the final delay from each outer completion loop."""
    pattern = (rf"\b{counter} = 5;\s*.*?while \({counter}-- > 0\)(.*?)"
               r"throw new AggregateException\(exceptions\);")
    rows = []
    for block in re.findall(pattern, source, re.S):
        catches = re.split(r"catch\s*\((\w+)(?: ex)?\)\s*", block)
        actions = catches[2::2]
        names = catches[1::2]
        require(names and names[-1] == "Exception" and len(rows) < len(terminal_actions)
                and len(names) == len(re.findall(r"\bcatch\b", block)), "Review generic completion catch")
        expected = terminal_actions[len(rows)]
        for action in actions[:-1]:
            exits = re.findall(r"\b(?:break|return|continue|throw)\b[^;]*;", action)
            require(exits == [expected] and not re.search(r"\b(?:if|when)\s*\(|Task\.Delay\b", action),
                    "Review immediate terminal completion action")
        delayed = actions[-1]
        require(delayed.count("await Task.Delay(TimeSpan.FromSeconds(5));") == 1
                and not re.search(r"\b(?:if|break|continue|return|throw|switch)\b", delayed),
                "Review the five-second delay after the last failure")
        rows.append(names[:-1])
    require(len(rows) == len(terminal_actions), "Review outer completion retry count")
    return rows


def check_runner_startup(host, worker):
    """Pin the null-coalescing chain and observable initialization order."""
    tools = host.partition("case WellKnownDirectory.Tools:")[2].partition("break;")[0]
    body = " ".join(re.sub(r"//[^\n]*", "", tools).split())
    keys = ('"RUNNER_TOOL_CACHE"', '"RUNNER_TOOLSDIRECTORY"', '"AGENT_TOOLSDIRECTORY"',
            "Constants.Variables.Agent.ToolsDirectory")
    lookup = " ?? ".join(f"Environment.GetEnvironmentVariable({key})" for key in keys)
    require(body == f"path = {lookup}; if (string.IsNullOrEmpty(path)) {{ path = Path.Combine( "
                    "GetDirectory(WellKnownDirectory.Work), Constants.Path.ToolDirectory); }",
            "Review the tools directory fallback order")
    writes = re.findall(r'jobContext\.SetRunnerContext\("(\w+)"', worker)
    require(writes == ["debug", "os", "arch", "name", "environment", "tool_cache"],
            "Review JobRunner context field order")
    for call in ("jobContext.InitializeJob(message,", "if (jobContext.Global.WriteDebug)",
                 'jobContext.SetRunnerContext("debug", "1");',
                 "jobContext.Global.Variables.TryGetValue(WellKnownDistributedTaskVariables.RunnerEnvironment,",
                 'jobContext.SetRunnerContext("environment", runnerEnvironment);',
                 "HostContext.GetDirectory(WellKnownDirectory.Tools);", "Directory.CreateDirectory(toolsDirectory);",
                 'jobContext.SetRunnerContext("tool_cache", toolsDirectory);',
                 "_tempDirectoryManager.InitializeTempDirectory(jobContext);",
                 "await jobExtension.InitializeJob(jobContext, message);"):
        _, found, worker = worker.partition(call)
        require(found, f"Review runner setup order at {call}")


def check_github_context(execution, extension):
    """Check the overlay and URL order, including which context wins."""
    for source, stages in (
        (execution, ['githubContext["token"] =', "if (!string.IsNullOrEmpty(githubJob))",
                     'githubContext["job"] =', 'foreach (var pair in githubDictionary)',
                     'githubContext[pair.Key] = pair.Value;', 'ExpressionValues["github"] = githubContext;']),
        (extension, [f'context.SetGitHubContext("{name}",' for name in
                     ("workspace", "server_url", "api_url", "graphql_url")] +
                    ["templateEvaluator.EvaluateStepEnvironment("]),
    ):
        for stage in stages:
            _, found, source = source.partition(stage)
            require(found, f"Review GitHub context order at {stage}")


def check_hook_order(sources):
    """Token presence alone would allow starting a hook before resolution."""
    for path, *steps in HOOK_ORDER:
        remaining = sources[path]
        for step in steps:
            _, found, remaining = remaining.partition(step)
            require(found, f"Review job hook order in {path} at {step}")


def check_action_identity(action):
    """Both input readers observe the pair set by ActionRunner, including on a reset."""
    before, webhook, body = action.partition("ExecutionContext.WriteWebhookPayload();")
    assignments, files, readers = body.partition("fileCommandManager.InitializeFiles(ExecutionContext, null);")
    require(webhook and files and "EvaluateStepInputs(" not in before + assignments,
            "Review action identity timing")
    require("Action.Reference is Pipelines.RepositoryPathReference repoPathReferenceAction &&" in assignments and
            "!string.Equals(repoPathReferenceAction.RepositoryType, Pipelines.PipelineConstants.SelfAlias, "
            "StringComparison.OrdinalIgnoreCase)" in assignments, "Review action repository selection")
    named, otherwise, reset = assignments.partition("else")
    for branch, expected in ((named, ("repoPathReferenceAction.Name", "repoPathReferenceAction.Ref")),
                             (reset, ("null", "null"))):
        values = re.findall(r'ExecutionContext\.SetGitHubContext\("action_(repository|ref)", ([^;]+)\);', branch)
        require(otherwise and values == [("repository", expected[0]), ("ref", expected[1])],
                "Review action identity assignments")
    require("inputs = EvaluateStepInputs(stepHost);" in readers and
            "inputs = templateEvaluator.EvaluateStepInputs(Action.Inputs," in readers,
            "Review action input readers")


def check_environment_comparers(execution, variables):
    """The staging key comparison and the destination comparison differ on Linux."""
    require(re.search(r"if \(isBackground\)\s*\{[^{}]*child\.DeferredEnvironmentVariables = "
                      r"new Dictionary<string, string>\(StringComparer\.OrdinalIgnoreCase\);", execution),
            "Review the background environment dictionary")
    getter = variables.partition("EnvironmentVariableKeyComparer")[2].partition("default:")[0]
    require(re.search(r"case Constants\.OSPlatform\.Linux:\s*"
                      r"(?:case Constants\.OSPlatform\.OSX:\s*)?return StringComparer\.Ordinal;", getter),
            "Review the Linux environment dictionary")


def check_job_context(docker, hook, worker):
    """An assignment's position is observable in toJSON(job)."""
    for source, order in ((docker, ["network", "id"]), (hook, ["id", "network"])):
        require(re.findall(r'JobContext\.Container\["(\w+)"\]\s*=', source) == order,
                "Review container context assignment order")
        block = source.partition("var service = new DictionaryContextData()")[2].partition("};")[0]
        require(re.findall(r'\["(\w+)"\]\s*=', block) == ["id", "ports", "network"],
                "Review service context assignment order")
    stages = ["jobContext.InitializeJob(", "jobExtension.InitializeJob(", "stepsRunner.RunAsync("]
    offsets = [worker.find(stage) for stage in stages]
    require(all(worker.count(stage) == 1 for stage in stages) and offsets == sorted(offsets),
            "Review job context initialization before step execution")


def check_command_table(registry, commands, policy):
    """Resolve own and inherited OmitEcho for every registered extension."""
    group = registry.partition('case "GitHub.Runner.Worker.IActionCommandExtension":')[2].partition("break;")[0]
    registered = re.findall(r'Add<T>\(extensions, "GitHub\.Runner\.Worker\.(\w+), Runner\.Worker"\);', group)
    require(registered and len(registered) == group.count('Add<T>') == len(set(registered)),
            "Review workflow command registration")
    classes = {name: (base.strip(), body) for name, base, body in re.findall(
        r"public (?:sealed|abstract) class (\w+CommandExtension) : ([^\n]+)\n    \{(.*?)\n    \}", commands, re.S)}
    expected = {"stop-commands": 2}
    for name in registered:
        require(name in classes, f"Missing registered command class {name}")
        base, body = classes[name]
        labels = re.findall(r'string Command => "([^"]+)";', body)
        require(len(labels) == 1, f"Review command label for {name}")
        label = labels[0]
        if label == "internal-set-repo-path":
            continue
        if base != "RunnerService, IActionCommandExtension":
            require(base in classes, f"Review command inheritance for {name}")
            body += classes[base][1]
        gates = re.findall(r"bool OmitEcho => (true|false);", body)
        require(len(gates) == 1 and label not in expected, f"Ambiguous echo gate for {name}")
        expected[label] = 4 if gates[0] == "true" else 5
    require(expected.get("add-mask") == 4, "Secret mask must suppress the raw echo")
    expected["add-mask"] = 3
    routes = re.findall(r'if name == "([^"]+)" \{ return (\d+); \}', policy)
    require(len(routes) == len(expected) and {name: int(route) for name, route in routes} == expected,
            "Review workflow command echo table")


def check_annotation_projection(commands, paths):
    """An exact workspace sets the repository but retains the translated file."""
    for source, stages in (
        (commands, ['file = container.TranslateToHostPath(file);', 'IOUtil.MakeRelative(file, repoPath)',
                    '!string.Equals(relativeSourcePath, file,', 'command.Properties["repo"] = repoName;',
                    'if (!string.IsNullOrEmpty(relativeSourcePath))',
                    'command.Properties[IssueCommandProperties.File] = relativeSourcePath.Replace(']),
        (paths, ['string MakeRelative(', '!path.StartsWith(folder,', 'return path;',
                 'path.Length == folder.Length', 'return string.Empty;',
                 'folder[folder.Length - 1]', 'return path.Substring(folder.Length);',
                 'path[folder.Length]', 'return path.Substring(folder.Length + 1);', 'return path;']),
    ):
        for stage in stages:
            _, found, source = source.partition(stage)
            require(found, f"Review workflow annotation path order at {stage}")


def check_job_mounts(info, provider):
    """Linux roots use first match. Each extra mapping is inserted at the front."""
    roots = re.findall(r'_pathMappings\.Add\(new PathMapping\(hostContext\.GetDirectory\(WellKnownDirectory\.(\w+)\), "(/[^"]+)"\)\);', info)
    require(roots == [("Work", "/__w"), ("Tools", "/__t"), ("Externals", "/__e")],
            "Review Linux container root priority")
    extra = re.findall(r'container\.AddPathTranslateMapping\((\w+), "([^"]+)"\);', provider)
    require(extra == [("tempHomeDirectory", "/github/home"), ("tempWorkflowDirectory", "/github/workflow")]
            and provider.count("container.AddPathTranslateMapping(") == len(extra),
            "Review job container inserts")


def check_input_paths(context):
    """The worker must only transform a clone of github and runner, in that order."""
    body = context.partition("static DictionaryContextData GetExpressionValues(")[2]
    body = body.partition("if (stepHost is ContainerStepHost)")[2].partition("return expressionValues;")[0]
    calls = re.findall(r'context\.UpdatePathsInExpressionValues\((.*?)\);', body)
    require("var expressionValues = context.ExpressionValues.Clone() as DictionaryContextData;" in body and
            calls == [f'"{root}", expressionValues, stepHost' for root in ("github", "runner")] and
            body.count("UpdatePathsInExpressionValues(") == len(calls),
            "Review action input clone and path traversal roots")
    traversal = context.partition("static void ResolvePathsInExpressionValuesDictionary(")[2]
    traversal = traversal.partition("if (dict[key] is StringContextData)")[0]
    require(re.search(r"if \(key == PipelineTemplateConstants\.HostWorkspace\)\s*{\s*continue;\s*}",
                      re.sub(r"//[^\n]*", "", traversal)), "Review host-workspace exclusion")


def check_feed_method(client, runner):
    """The job record identifies the route. The step id belongs to the wrapper."""
    _, start, body = client.partition("public virtual async Task AppendTimelineRecordFeedAsync(")
    body, end, _ = body.partition("return;")
    require(start and end, "Review timeline feed boundaries")
    code = " ".join(body.split())
    location = re.search(r'Guid locationId = new Guid\("([0-9a-f-]+)"\);', code)
    require(location and f'const FEED_LOCATION_ID: &str = "{location[1]}";' in runner and
            "new HttpMethod(\"POST\")" in code and
            "timelineId = timelineId, recordId = recordId };" in code and
            "new ObjectContent<TimelineRecordFeedLinesWrapper>(lines, new VssJsonMediaTypeFormatter(true))" in code and
            "version: new ApiResourceVersion(5.1, 1)" in code and
            'const TASK_API_VERSION: &str = "5.1-preview.1";' in runner,
            "Review timeline feed operation, identity and version")


def check_raw_reader(client, broker):
    """A successful raw response can yield no value without a retryable fault."""
    _, start, body = client.partition("protected async Task<T> ReadContentAsAsync<T>(")
    body, end, _ = body.partition("protected virtual async Task<T> ReadJsonContentAsync<T>(")
    require(start and end, "Review raw client reader boundaries")
    code = " ".join(re.sub(r"//[^\n]*", "", body).split())
    require("else if (isJson) { return await ReadJsonContentAsync<T>(response, cancellationToken)"
            ".ConfigureAwait(false); } } catch (JsonReaderException) { } return default(T);" in code,
            "Review raw client default value")
    _, start, poll = broker.partition("message = await _brokerServer.GetRunnerMessageAsync(")
    _, end, result = poll.partition("_getMessagesTokenSource.Token);")
    require(start and end and " ".join(result.split()).startswith(
        "if (message == null) { continue; } return message;"), "Review null broker message handling")


def check_lease_order(source):
    """Check the pool overload only. The raw Run Service has another reply type."""
    _, signature, body = source.partition("private async Task RenewJobRequestAsync(IRunnerServer ")
    body, end, _ = body.partition("private void UpdateAgentNameIfNeeded(")
    require(signature and end, "Review pool renewal method boundaries")
    # The nullable read in the log interpolation can throw before the grant.
    # An exception in the preceding await instead keeps the old request.
    sequence = [
        "request = await runnerServer.RenewAgentRequestAsync(",
        'Trace.Info($"Successfully renew job request {requestId}, job is valid till {request.LockedUntil.Value}");',
        "if (!firstJobRequestRenewed.Task.IsCompleted)",
        "firstJobRequestRenewed.TrySetResult(0);",
        "UpdateAgentNameIfNeeded(request.ReservedAgent?.Name);",
        "if (encounteringError > 0)", "encounteringError = 0;",
        "runnerServer.SetConnectionTimeout(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(60));",
        "catch (Exception ex)", "encounteringError++;", "if (firstRenewRetryLimit-- > 0)",
        "remainingTime = request.LockedUntil.Value + TimeSpan.FromMinutes(5) - DateTime.UtcNow;",
        "if (remainingTime > TimeSpan.Zero)", "if (encounteringError > 5)",
        "await runnerServer.RefreshConnectionAsync(RunnerConnectionType.JobRequest, TimeSpan.FromSeconds(30));",
        "await HostContext.Delay(delayTime, token);",
    ]
    for step in sequence:
        _, found, body = body.partition(step)
        require(found, f"Review pool renewal order at {step}")


def check_completion(contracts, decoder, sources):
    methods = completion_catches(sources[WORKER], "completeJobRetryLimit", ("break;", "return TaskResult.Failed;"))
    queue = completion_catches(sources[DISPATCH], "completeJobRequestRetryLimit", ("return;",))
    require(len(methods) == 2 and len(queue) == 1 and
            methods[0] == ["VssUnauthorizedException", "TaskOrchestrationJobNotFoundException"],
            "Review Run Service and queue completion retry loops")
    original = sources["Sdk/DTWebApi/WebApi/Exceptions.cs"]
    namespace = re.search(r"^namespace ([\w.]+)", original, re.M)
    require(namespace is not None, "Review completion SDK namespace")
    production = contracts.partition("\nterminal_completion plan_event key name =")[2].split("\n\n", 1)[0]
    require(f"text_eq key {bytes_literal('VssAccessCheckException')}) false" in production,
            "Review completion TypeKey mapping precedence")
    # The first alias in the source belongs to the named plan exception.
    # InvalidLicenseHubException also declares that alias. It is not among
    # the catches, and its distinct SDK name must never enter either set.
    entries = re.findall(r'\[ExceptionMapping\("0\.0", "3\.0", "(\w+)", "([^"]+)"\)\]\s*'
                         r'public sealed class (\w+) : DistributedTaskException', original)
    groups = []
    for names in (methods[1], queue[0]):
        group = []
        for name in names:
            aliases = [(alias, kind) for key, alias, kind in entries if key == name]
            expected = [name] + (["InvalidLicenseHubException"] if name == "TaskOrchestrationPlanNotFoundException" else [])
            require([kind for _, kind in aliases] == expected and len(set(alias for alias, _ in aliases)) == 1,
                    f"Review completion type mappings for {name}")
            require(decoder.count(f'"{aliases[0][0]}"') == 1, f"Review completion v14 alias for {name}")
            group.append("text_eq name " + bytes_literal(f"{namespace[1]}.{name}".lower()))
        groups.append("(" + " || ".join(group) + ")")
    require(" ".join(production.split()).endswith(f"(cond plan_event {groups[0]} {groups[1]})"),
            "Review terminal plan and queue catches")


def check_legacy_result(source, dispatch):
    """The VSS serializer camel-cases names and preserves the rest of the word."""
    members = re.findall(r"\[EnumMember\]\s+(\w+)\s*=\s*(\d+)\s*,", source)
    require(len(members) == source.count("[EnumMember") == 6, "Review TaskResult enum members")
    definition = dispatch.partition("\nlegacy_result code =")[2].split("\n\n", 1)[0]
    expected = [(number, bytes_literal(name[0].lower() + name[1:])) for name, number in members]
    actual = re.findall(r"\(eqb code (\d+)\) \(Some (\[ [0-9, ]+ \])\)", definition)
    require(actual == expected, "Review TaskResult numeric values and camel-case names")


def check_results_delivery(queue, client):
    """Both exception handlers share the same cumulative count. Reserve before sending."""
    increment = "_resultsServiceExceptionsCount++;"
    limit = "if (!_resultsServiceOnly && _resultsServiceExceptionsCount > 3)"
    require(queue.count("_resultsServiceExceptionsCount") == 5 and queue.count(limit) == 2,
            "Review Results exception count, reset and retirement")
    for operation in ("await UploadResultsJobLogFile(file)", "await _resultsServer.UpdateResultsWorkflowStepsAsync("):
        for stage in (operation, "catch (Exception ", increment, limit, "_resultsClientInitiated = false;"):
            _, found, queue = queue.partition(stage)
            require(found, f"Review Results failure handling at {stage}")
    for stage in ('String.Equals(r.RecordType, "Task", StringComparison.Ordinal)',
                  "stepRecords.GroupBy(r => r.ParentId)", "ChangeOrder = m_changeIdCounter++,",
                  "foreach (var request in stepUpdateRequests)", "await SendRequest<StepsUpdateRequest>"):
        _, found, client = client.partition(stage)
        require(found, f"Review Results step ordering at {stage}")


def check_results(client, contracts, dispatch):
    """Follow each C# fall-through case to its published numeric enum value."""
    for source, target, count in [("TimelineRecordState", "Status", 3), ("TaskResult", "Conclusion", 5)]:
        values = dict(re.findall(rf"\b({target}\w+)\s*=\s*(\d+)", contracts))
        entries = re.findall(rf"((?:case {source}\.\w+:\s*)+)return {target}\.({target}\w+);", client)
        cases = [(name, result) for labels, result in entries
                 for name in re.findall(rf"case {source}\.(\w+):", labels)]
        require(len(cases) == count == client.count(f"case {source}."), f"Review {source} conversion cases")
        definition = dispatch.split(f"\nresults_{target.lower()} label =", 1)[-1].split("\n\n", 1)[0]
        for name, result in cases:
            number = values.get(result)
            expected = f"text_eq label {bytes_literal(name.lower())}) {number}"
            require(number is not None and re.search(re.escape(expected) + r"\b", definition),
                    f"Review Results mapping {source}.{name} to {result}")


def check_expression_lexer(lexer, constants, spec):
    """Check both suffix gates and the ordered keyword lookup at the pin."""
    kinds = ("EndGroup", "EndParameters", "EndIndex", "Wildcard", "PropertyName", "NamedValue")
    for suffix in ("StartIndex", "Dereference"):
        branch = lexer.partition(f"case TokenKind.{suffix}:")[2].partition("break;")[0]
        arguments = branch.partition("legal = CheckLastToken(")[2].partition(");")[0]
        require(arguments.split(", ") == [f"TokenKind.{kind}" for kind in kinds],
                f"Review allowed predecessors for {suffix}")

    body = lexer.partition("private Token ReadKeywordToken()")[2].partition("private Token ReadStringToken()")[0]
    names = re.findall(r"str\.Equals\(ExpressionConstants\.(\w+), StringComparison\.Ordinal\)", body)
    require(names == ["Null", "True", "False", "NaN", "Infinity"] and
            0 <= body.find("CreateToken(TokenKind.PropertyName,") < body.find("str.Equals(") <=
            body.rfind("str.Equals(") < body.find("CreateToken(TokenKind.Function,") <
            body.find("CreateToken(TokenKind.NamedValue,"),
            "Review expression keyword precedence")
    words = dict(re.findall(r'String (\w+) = "(\w+)";', constants))
    table = spec.partition("\nexpression_word name call =\n")[2].partition("\n\n")[0]
    entries = re.findall(r"\(text_eq name (\[[\d, ]+\])\) (\w+)", table)
    expected = [(bytes_literal(words.get(name, "")), name.title() + "Word") for name in names]
    require(entries == expected and table.rstrip(")").endswith("cond call CallWord NameWord"),
            "Review expression literal spellings and call lookahead")


def check_expression_functions(sources, rules, spec):
    """Match the two registration paths to the proved dispatch and arity table."""
    sdk = sources[f"{EXPRESSIONS}/ExpressionConstants.cs"]
    builtins = re.findall(r'AddFunction<(\w+)>\("(\w+)", (\d+), (\d+|Byte.MaxValue)\);', sdk)
    require(len(builtins) == len({name.lower() for _, name, _, _ in builtins}) ==
            len({kind for kind, _, _, _ in builtins}) == 8 and sdk.count("AddFunction<") == 9,
            "Review the SDK expression function registrations")
    signature = r"ExpressionFunctions\.Add\(new FunctionInfo<(\w+)Function>\(PipelineTemplateConstants\.(\w+), (\d+), (\d+|byte\.MaxValue)\)\)"
    for path in STEP_EXECUTORS:
        entries = re.findall(signature, sources[path])
        expected = {(name, name, "0", "0") for name in ("Always", "Cancelled", "Failure", "Success")}
        expected.add(("HashFiles", "HashFiles", "1", "byte.MaxValue"))
        require(set(entries) == expected and len(entries) == sources[path].count("ExpressionFunctions.Add") == 5,
                f"{path}: review worker expression registrations")
    builtin_calls = [*builtins, ("HashFiles", "hashFiles", "1", "byte.MaxValue")]
    for kind, name, low, high in builtin_calls:
        maximum = "255" if high.lower() == "byte.maxvalue" else high
        key = bytes_literal(name.lower())
        require(f"result ≡ types.{kind}Call ↔ name.now ≡ {key}" in rules,
                f"Review the spelling or dispatch for {name}")
        limit = (f"cond (leb {low} n && leb n {maximum})" if kind == "Case"
                 else f"check_range {low} {maximum} n")
        require(f"arity {kind}Call n = {limit}" in spec, f"Review parameter bounds for {name}")
    require("arity StatusCall n = check_range 0 0 n" in spec, "Review status function parameters")


def check_action_schema(definitions, spec):
    """Project the pinned member names and the allowed (handler, member) pairs."""
    def variant(key):
        return "PluginKey" if key == "plugin" else "".join(part.capitalize() for part in key.split("-"))

    root = definitions["action-root"]["mapping"]
    require(root.get("loose-key-type") == "non-empty-string" and root.get("loose-value-type") == "any",
            "Review loose action root fields")
    handlers = {"container-runs": "Docker", "node-runs": "Node", "plugin-runs": "Plugin", "composite-runs": "Composite"}
    require(definitions["runs"]["one-of"] == list(handlers), "Review runs alternatives")
    fields = set()
    expected = set()
    for name, handler in handlers.items():
        mapping = definitions[name]["mapping"]
        require(set(mapping) == {"properties"}, f"Review loose fields or inheritance in {name}")
        for key in mapping["properties"]:
            fields.add(key)
            expected.add(f"run_member {handler} {variant(key)} = true")
    expected.add("run_member _ _ = false")
    clauses = re.findall(r"^run_member .+$", spec, re.MULTILINE)
    require(set(clauses) == expected and len(clauses) == len(expected) and clauses[-1] == "run_member _ _ = false",
            "Review handler membership against the runs alternatives")
    require(definitions["composite-steps"]["sequence"] == {"item-type": "composite-step"} and
            definitions["composite-step"]["one-of"] == ["run-step", "uses-step"],
            "Review the alternatives for embedded composite steps")
    # Each ambiguous step must narrow to one schema. A required field is
    # positive, a forbidden field negative, an optional field unconstrained.
    step_keys = set()
    flags = {"run": "run", "uses": "uses", "shell": "shell",
             "working-directory": "directory", "with": "arguments"}
    alternatives = []
    for name in definitions["composite-step"]["one-of"]:
        mapping = definitions[name]["mapping"]
        require(set(mapping) == {"properties"}, f"Review loose fields in {name}")
        props = mapping["properties"]
        required = {k for k, value in props.items() if isinstance(value, dict) and value.get("required")}
        require(required <= flags.keys() and set(props) - flags.keys() == {"id", "name", "env", "if", "continue-on-error"},
                f"Review the shared fields of {name}")
        step_keys.update(props)
        terms = [value for key, value in flags.items() if key in required]
        terms.extend(f"not {value}" for key, value in flags.items() if key not in props)
        alternatives.append("(" + " && ".join(terms) + ")")
    shape = spec.partition("\nstep_shape run uses shell directory arguments =\n")[2].partition("\n\n")[0]
    require(shape.strip() == " || ".join(alternatives), "Review step requirements against the action schema")

    require(definitions["inputs"]["mapping"] == {
        "loose-key-type": "non-empty-string", "loose-value-type": "input",
    } and definitions["input"]["mapping"] == {
        "properties": {"default": "input-default-context"},
        "loose-key-type": "non-empty-string", "loose-value-type": "any",
    }, "Review action input definitions")
    defaults = definitions["input-default-context"]
    names = [key for key in defaults["context"] if "(" not in key]
    functions = [key for key in defaults["context"] if "(" in key]
    rule = spec.partition("\ninput_context key =\n")[2].partition("\n\n")[0]
    expected = " || ".join("text_eq key " + bytes_literal(key) for key in names)
    require(defaults["string"] == {} and functions == ["hashFiles(1,255)"]
            and " ".join(rule.split()) == expected, "Review action input default context")

    require(definitions["outputs"]["mapping"] == {
        "loose-key-type": "non-empty-string", "loose-value-type": "output-definition",
    }, "Review action output definitions")
    outputs = definitions["output-definition"]["mapping"]
    require(outputs == {"properties": {"description": "string", "value": "output-value"}},
            "Review optional output properties")
    docker = definitions["container-runs-env"]
    require(docker["mapping"] == {"loose-key-type": "non-empty-string", "loose-value-type": "string"}
            and docker["context"] == ["inputs"] and definitions["output-value"]["string"] == {},
            "Review container environment and action output types")
    # Derive allowed named values from the schema, including the common inputs entry.
    contexts = definitions["output-value"]["context"]
    require(contexts.count("inputs") == 1, "Review common action input context")
    checks = " || ".join("text_eq key " + bytes_literal(key) for key in contexts if key != "inputs")
    context = spec.partition("\nmetadata_context output key =\n")[2].partition("\n\n")[0]
    require(" ".join(context.split()) == f"text_eq key {bytes_literal('inputs')} || (output && ( {checks}))",
            "Review action metadata expression contexts")

    for function, keys, fallback in (("root_field", root["properties"], "Extra"), ("run_field", fields, "Invalid"),
                                     ("step_field", step_keys, "UnknownStepField"),
                                     ("output_field", outputs["properties"], "UnknownOutputField")):
        body = spec.partition(f"\n{function} key =\n")[2].partition("\n\n")[0]
        pairs = re.findall(r"\(text_eq key (\[[\d, ]+\])\) (\w+)", body)
        renamed = {"env": "StepEnv", "name": "StepName", "if": "Condition"} if function == "step_field" else {}
        if function == "output_field":
            renamed = {key: "Output" + variant(key) for key in keys}
        expected = {(bytes_literal(key), renamed.get(key, variant(key))) for key in keys}
        require(set(pairs) == expected and len(pairs) == len(keys) and
                body.rstrip(")").endswith(" " + fallback), f"Review ordinal names for {function}")


def check_output_schema(definitions):
    mapping = definitions["job-outputs"]["mapping"]
    require(mapping["loose-key-type"] == "non-empty-string" and
            definitions["non-empty-string"]["string"]["require-non-empty"] is True and
            mapping["loose-value-type"] == "string-runner-context",
            "Review the job output name and value schema")


def verify(root, upstream):
    action = upstream / "src/Runner.Worker/action_yaml.json"
    check_action_schema(json.loads(action.read_text(encoding="utf-8-sig"))["definitions"],
                        read(root / "manifest_rules/specs/Lib.antt"))
    schema = upstream / "src/Sdk/DTPipelines/workflow-v1.0.json"
    check_output_schema(json.loads(schema.read_text(encoding="utf-8-sig"))["definitions"])
    sources = {}
    for lib, names, anchors in REFERENCE:
        for path, *expressions in anchors:
            if path not in sources:
                sources[path] = read(upstream / "src" / path)
            for expression in expressions:
                require(expression in sources[path], f"{lib} {names}: review {path}, missing {expression!r}")
    decoder = read(root / "src/legacy_failure.rt")
    exception_types = read(root / "exception_rules/specs/Lib.antt")
    wrapped = sources["Sdk/WebApi/WebApi/WrappedException.cs"]
    aliases = re.findall(r'value\.Replace\("([^"]+)", "GitHub"\)', wrapped)
    require(len(aliases) == 3 and ', '.join(f'"{alias}"' for alias in aliases) in decoder.split("#[test]")[0],
            "Review WrappedException.TypeName namespace priority")
    require(f"text_eq key {bytes_literal('VssAccessCheckException')}) 1" in exception_types,
            "Review the VSS shared exception key")
    check_github_context(sources[EXECUTION], sources[JOB_EXTENSION])
    check_hook_order(sources)
    check_action_identity(sources[ACTION])
    check_environment_comparers(sources[EXECUTION], sources["Runner.Common/Util/VarUtil.cs"])
    check_job_context(sources["Runner.Worker/ContainerOperationProvider.cs"],
                      sources["Runner.Worker/Container/ContainerHooks/ContainerHookManager.cs"], sources[WORKER])
    check_job_mounts(sources["Runner.Worker/Container/ContainerInfo.cs"],
                     sources["Runner.Worker/ContainerOperationProvider.cs"])
    check_annotation_projection(sources["Runner.Worker/ActionCommandManager.cs"], sources["Runner.Sdk/Util/IOUtil.cs"])
    check_command_table(sources["Runner.Common/ExtensionManager.cs"], sources["Runner.Worker/ActionCommandManager.cs"],
                        read(root / "command_rules/src/lib.rt").split("pub fn command_route(", 1)[1].split("\n}", 1)[0])
    check_input_paths(sources[EXECUTION])
    check_runner_startup(sources["Runner.Common/HostContext.cs"], sources[WORKER])
    check_feed_method(sources["Sdk/DTGenerated/Generated/TaskHttpClientBase.cs"], read(root / "src/legacy_job.rt"))
    check_raw_reader(sources[RAW_CLIENT], sources[BROKER_LISTENER])
    check_lease_order(sources[DISPATCH])
    check_completion(exception_types, decoder.split("#[test]")[0], sources)
    check_exception_names(exception_types, decoder.split("#[test]")[0], sources, {
        "Sdk/DTWebApi/WebApi/Exceptions.cs": (
            "AccessDeniedException", "TaskAgentNotFoundException", "TaskAgentPoolNotFoundException",
            "TaskAgentSessionExpiredException", "TaskAgentAccessTokenExpiredException",
            "UnresolvableActionDownloadInfoException", "NonRetryableActionDownloadInfoException",
        ),
        "Sdk/WebApi/WebApi/Exceptions/RunnerNotFoundException.cs": ("RunnerNotFoundException",),
        "Sdk/WebApi/WebApi/Exceptions/HostedRunnerDeprovisionedException.cs": ("HostedRunnerDeprovisionedException",),
        "Sdk/Common/Common/Exceptions/AuthenticationExceptions.cs": ("VssUnauthorizedException",),
    })
    # Follow the transient CurlException names to their actual numeric enum
    # values. This catches both a changed SDK list and a renumbering.
    constants = dict(re.findall(r"\b(CURLE_\w+)\s*=\s*(\d+)", sources["Sdk/Common/Common/VssCommonConstants.cs"]))
    network = sources["Sdk/Common/Common/VssNetworkHelper.cs"]
    selected = re.findall(r"curlErrorCode == CurlErrorCode\.(CURLE_\w+)", network)
    declared = read(root / "backoff_rules/specs/Lib.antt").split("retryable_curl (pos n) =", 1)[1].split(
        "retryable_curl _ =", 1)[0]
    require(len(selected) == 13 and [constants.get(code) for code in selected] == re.findall(r"eqb n (\d+)", declared),
            "Review the SDK transient curl codes against VssNetworkHelper")
    dispatch = read(root / "wire_rules/specs/Lib.antt")
    issuer = re.search(r'error\?\.Source == "([^"]+)"', sources[BROKER_CLIENT]).group(1)
    require(f"text_eq source {bytes_literal(issuer)}" in dispatch, "Review the broker error issuer")
    for route, name in enumerate(["RunnerSessionInvalid", "RunnerVersionTooOld", "AcknowledgeJobNotFound",
                                  "RunnerNotFound", "HostedRunnerDeprovisioned"], 1):
        kind = re.search(rf'\b{name} = "([^"]+)"', sources[BROKER_KINDS]).group(1)
        require(f"case BrokerErrorKind.{name}:" in sources[BROKER_CLIENT] and
                f"text_eq kind {bytes_literal(kind)}) {route}" in dispatch, f"Review broker error {name}")
    check_legacy_result(sources[TASK_RESULT], dispatch)
    check_results_delivery(sources["Runner.Common/JobServerQueue.cs"], sources[RESULTS_CLIENT])
    check_results(sources[RESULTS_CLIENT], sources[RESULTS_CONTRACTS], dispatch)
    for file, field, route in [("BrokerMigrationMessage", "MessageType", 1),
                               ("TaskAgentMessageTypes", "ForceTokenRefresh", 2),
                               ("RunnerRefreshConfigMessage", "MessageType", 3)]:
        original = sources[f"{AGENT_MESSAGES}/{file}.cs"]
        tag = re.search(rf'\b{field} = "([^"]+)"', original).group(1)
        require(f"text_eq kind {bytes_literal(tag)}) {route}" in dispatch, f"Missing exact control tag for {tag}")
    wire = read(root / "wire_rules/src/lib.rt")
    for name, file, field in [
        ("shutdown_message", SHUTDOWN, "MessageType"),
        ("inline_message", f"{AGENT_MESSAGES}/JobRequestMessageTypes.cs", "PipelineAgentJobRequest"),
        ("run_service_message", f"{AGENT_MESSAGES}/JobRequestMessageTypes.cs", "RunnerJobRequest"),
    ]:
        tag = re.search(rf'\b{field} = "([^"]+)"', sources[file]).group(1)
        contract = wire.split(f"pub fn {name}(", 1)[1].split("\n{", 1)[0]
        require(f"SameButCase kind.now {bytes_literal(tag)}" in contract, f"Review {field} tag")
    hosting = read(root / "hosted_rules/specs/Lib.antt")
    for rule, path, variable, count in [
        ("github_host", URL_UTIL, "gitHubUrl", 5),
        ("pipelines_host", SETTINGS, "serverUrl", 2),
        ("broker_host", SETTINGS, "serverUrlV2", 5),
    ]:
        source = sources[path].split("bool IsHostedServer", 1)[1].split("\n        }", 1)[0]
        hosts = re.findall(rf'{variable}\.Host(?:\.EndsWith\(|, )"([^"]+)", StringComparison.OrdinalIgnoreCase', source)
        require(len(hosts) == count, f"Review C# host rules for {variable}")
        clauses = hosting.split(f"{rule} host =", 1)[1].split("\n\n", 1)[0]
        for hostname in hosts:
            operation = "ends_with" if hostname.startswith(".") else "list_eq"
            require(f"{operation} byte_eq host {bytes_literal(hostname)}" in clauses,
                    f"Missing {rule} proof for {hostname}")
    handlers = re.findall(r'string.Equals\(usingToken.Value, "(\w+)", StringComparison.OrdinalIgnoreCase\)',
                          sources[MANIFEST])
    require(handlers == ["docker", "node12", "node16", "node20", "node24", "composite"],
            "Review C# action handler dispatch")
    legacy_handlers = re.findall(r'string.Equals\(usingToken.Value, "(\w+)", StringComparison.OrdinalIgnoreCase\)',
                                 sources[LEGACY_MANIFEST])
    require(handlers == legacy_handlers, "Review differences between C# action manifest managers")
    runtime = read(root / "workflow_rules/src/lib.rt").split("pub fn select_node_runtime(", 1)[1].split("\n}", 1)[0]
    for handler in handlers:
        if handler.startswith("node"):
            require(f"SameButCase requested.now {bytes_literal(handler)}" in runtime,
                    f"Review Node runtime proof for {handler}")
    manifest = read(root / "manifest_rules/src/lib.rt")
    for handler in handlers:
        expected = "Node" if handler.startswith("node") else handler.capitalize()
        clause = f"SameButCase using.now {bytes_literal(handler)} → result ≡ types.{expected}"
        require(clause in manifest, f"Missing handler proof for {handler}")
    rules = read(root / "syntax_rules/src/lib.rt")
    syntax_spec = read(root / "syntax_rules/specs/Lib.antt")
    check_expression_lexer(sources[LEXER], sources[f"{EXPRESSIONS}/ExpressionConstants.cs"], syntax_spec)
    check_expression_functions(sources, rules, syntax_spec)
    check_tags(sources[CONTEXT], CONTEXT, "context_token_kind", {
        "String": "STRING", "Array": "ARRAY", "Dictionary": "OBJECT", "Boolean": "BOOLEAN",
        "Number": "NUMBER", "CaseSensitiveDictionary": "OBJECT",
    }, rules)
    check_tags(sources[TEMPLATE], TEMPLATE, "template_token_kind", {
        "String": "STRING", "Sequence": "ARRAY", "Mapping": "OBJECT", "BasicExpression": "EXPRESSION",
        "InsertExpression": "INSERT", "Boolean": "BOOLEAN", "Number": "NUMBER", "Null": "NULL",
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
