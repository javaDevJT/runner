"""Check the raw SDK sender overloads and their two response dispatch tables."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re

from upstream import require, source_range
from wire import Route

WEB = "src/Sdk/WebApi/WebApi/"
BROKER = WEB + "BrokerHttpClient.cs"
RUN = "src/Sdk/RSWebApi/RunServiceHttpClient.cs"
LAUNCH = WEB + "LaunchHttpClient.cs"
RESULTS = WEB + "ResultsHttpClient.cs"
CLIENT = {"Broker": BROKER, "JobReference": RUN, "Job": RUN,
          "Launch": LAUNCH, "Results": RESULTS, "SignedBlob": RESULTS}
TYPED = {
    "@TaskAgentSession": ("Session", False),
    "@TaskAgentMessage": ("Message", True),
    "@AgentJobRequestMessage": ("Run", True),
    "@RenewJobResponse": ("Run", True),
}
GRANT = {
    "@GetSignedStepSummaryURLResponse": "Summary",
    "@GetSignedStepLogsURLResponse": "StepLog",
    "@GetSignedJobLogsURLResponse": "JobLog",
    "@GetSignedDiagnosticLogsURLResponse": "Diagnostic",
}
SEND = re.compile(r"\bawait\s+(Send2?Async)(?:<(\w+)>)?\s*\((.*?)\);", re.S)


def result_client(route: Route, code: str | None) -> str:
    """Turn the declared return type, verb and error-read flag into the expected profile."""
    operation = route.operation
    if route.response == "successful status":
        mode, name, reads = "Complete", "", False
    elif route.response == "discard object on success":
        require(route.method in ("Post", "Delete"), f"{operation}: unexpected discard verb")
        name, reads = "object", route.method == "Post"
        mode = "(Ignore " + str(reads).lower() + ")"
    else:
        require(route.response in TYPED, f"{operation}: unrecognized raw result type")
        mode, reads = TYPED[route.response]
        name = route.response[1:]
    if code is not None:
        matches = SEND.findall(code)
        require(len(matches) == 1, f"{operation}: need one raw result helper")
        helper, kind, arguments = matches[0]
        require((helper, kind) == ("SendAsync" if name else "Send2Async", name),
                f"{operation}: unexpected result helper or type")
        require(re.findall(r'\bnew HttpMethod\("(\w+)"\)', code) == [route.method.upper()],
                f"{operation}: unexpected raw method")
        flags = re.findall(r"\breadErrorBody\s*:\s*(\w+)", arguments)
        require(flags == (["true"] if reads else []), f"{operation}: error read changed")
    op = "CompleteJob" if operation == "Complete" else operation
    return f"profile {op} = Some {mode}"


def direct_client(route: Route, code: str | None) -> str:
    """Follow the actual generic arguments to the Results and Launch helpers."""
    op = route.operation
    if route.base == "Launch":
        require(route.response == "@ActionDownloadInfoResponseCollection" and
                route.request == "@ActionReferenceRequestList", f"{op}: unknown Launch exchange")
        if code is not None:
            require(re.findall(r"\bawait GetLaunchSignedURLResponse<(\w+)>", code)
                    == [route.request[1:]] * 2, f"{op}: review both Launch request versions")
            require(re.findall(r"\bawait ReadJsonContentAsync<(\w+)>", code)
                    == [route.response[1:], route.response[1:], "ActionDownloadResolutionErrorCollection"],
                    f"{op}: review Launch success and error types")
        return f"reader {op} s helpful = Launch (reply helpful s)"
    if route.base == "SignedBlob":
        require(route.method == "Put" and route.response == "success or error",
                f"{op}: unexpected storage method or result")
        if code is not None:
            require(code.count("await SendAsync(") == 1 and
                    code.count("HttpCompletionOption.ResponseHeadersRead") == 1 and
                    code.count("if (!response.IsSuccessStatusCode)") == 1 and
                    "ReadJsonContentAsync" not in code, f"{op}: storage reply changed")
        return f"reader {op} _ _ = Upload"
    require(route.method == "Post" and route.request.startswith("@"), f"{op}: review Results method")
    if route.response == "@CreateMetadataResponse":
        call, mode = f"SendRequest<{route.request[1:]}>", "Metadata"
    else:
        require(route.response in GRANT, f"{op}: unrecognized Results reader")
        call = f"GetResultsSignedURLResponse<{route.request[1:]}, {route.response[1:]}>"
        mode = "Grant " + GRANT[route.response]
    if code is not None:
        require(code.count("await " + call + "(") == 1, f"{op}: review Results helper types")
    return f"reader {op} _ _ = {mode}"


def launch_order(server: str, client: str) -> None:
    """Keep dispatch, status checks, reads and exception classes in execution order."""
    dispatch = re.findall(
        r"if\s*\([^)]*displayHelpfulActionsDownloadErrors[^)]*\)|"
        r"return _launchClient\.\w+", server)
    require(dispatch == [
        "if (!displayHelpfulActionsDownloadErrors)",
        "return _launchClient.GetResolveActionsDownloadInfoAsync",
        "return _launchClient.GetResolveActionsDownloadInfoAsyncV2",
    ], "review Launch version selection")
    # Restrict the scan to the two public resolution methods. The HTTP sender
    # and the nullable authentication and package helpers follow them.
    methods = client.split("private async Task<HttpResponseMessage>", 1)[0]
    found = re.findall(
        r"\bGetResolveActionsDownloadInfoAsync\w*|\bif\s*\([^\n]*\)|"
        r"\bawait ReadJsonContentAsync<\w+>|\bthrow new \w+", methods)
    read = "await ReadJsonContentAsync<ActionDownloadInfoResponseCollection>"
    require(found == [
        "GetResolveActionsDownloadInfoAsync", read,
        "GetResolveActionsDownloadInfoAsyncV2", "if (response.IsSuccessStatusCode)", read,
        "if (response.StatusCode == HttpStatusCode.UnprocessableEntity)",
        "await ReadJsonContentAsync<ActionDownloadResolutionErrorCollection>",
        "if (errors?.Errors != null && errors.Errors.Any())",
        "throw new UnresolvableActionDownloadInfoException",
        "if (response.StatusCode == HttpStatusCode.TooManyRequests)",
        "throw new NonRetryableActionDownloadInfoException", "throw new Exception",
    ], "review Launch status, reader and exception order")


def clients(source: dict[str, list[str]]) -> None:
    """The pin has four subclasses, seven result helpers and six direct sends."""
    subclasses = [(path, name) for path, lines in source.items() if path.endswith(".cs")
                  for name in re.findall(r"\bclass\s+(\w+)\s*:\s*RawHttpClientBase\b", "\n".join(lines))]
    require(sorted(subclasses) == sorted((path, Path(path).stem) for path in set(CLIENT.values())),
            "raw HTTP client set changed")
    for path, count in ((BROKER, 4), (RUN, 3), (LAUNCH, 1), (RESULTS, 5)):
        code = "\n".join(source[path])
        require(len(re.findall(r"\bawait\s+Send2?Async\b", code)) == count,
                f"{path}: raw send count changed")
    base = "\n".join(source[WEB + "RawHttpClientBase.cs"])
    require(base.count("Boolean readErrorBody = false") == 3, "review default error read policy")
    launch_order("\n".join(source["src/Runner.Common/LaunchServer.cs"]), "\n".join(source[LAUNCH]))
    results = "\n".join(source[RESULTS])
    require(re.findall(r"\bawait ReadJsonContentAsync<(\w+)>", results) == ["T", "CreateMetadataResponse"]
            and results.count("if (!jsonResponse.Ok)") == 1
            and results.count("HttpCompletionOption.ResponseContentRead") == 2,
            "review direct Results readers")
    for server in ("LaunchServer", "ResultsServer"):
        code = "\n".join(source[f"src/Runner.Common/{server}.cs"])
        require(code.count("new RawHttpMessageHandler(new NoOpCredentials(null), settings)") == 1,
                f"{server}: changed raw credential handler")


def check(root: Path, routes: list[Route], source: dict[str, list[str]] | None) -> int:
    if source is not None:
        clients(source)
    result_rows, direct_rows = [], []
    for route in routes:
        if route.base not in CLIENT:
            continue
        path, start, stop = source_range(route.source.split(",")[0], source)
        require(path == CLIENT[route.base], f"{route.operation}: wrong raw SDK client")
        code = None if source is None else "\n".join(source[path][start - 1:stop])
        if path in (RUN, BROKER):
            result_rows.append(result_client(route, code))
        else:
            direct_rows.append(direct_client(route, code))
    require((len(result_rows), len(direct_rows)) == (7, 12), "review raw operation coverage")
    for package, key, rows, default in (
        ("raw_reader", "profile", result_rows, "profile _ = None"),
        ("direct_reader", "reader", direct_rows, "reader _ _ _ = Other"),
    ):
        lines = (root / package / "specs/Lib.antt").read_text().splitlines()
        clauses = [line for line in lines if line.startswith(key + " ")]
        require(clauses and clauses[-1] == default and Counter(clauses[:-1]) == Counter(rows),
                f"{package}: response dispatch differs from the raw SDK client")
    return len(result_rows) + len(direct_rows)
