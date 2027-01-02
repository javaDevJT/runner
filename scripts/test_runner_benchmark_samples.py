import base64
import csv
from contextlib import redirect_stderr, redirect_stdout
import io
import itertools
import json
import math
import os
from pathlib import Path
import random
import runpy
from statistics import median
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from runner_benchmark_samples import HEADER, RUNNERS, combine, paired_samples
from runner_fixture import jit_config, run_fixture_job


class PairedExportTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.rows = [dict(pair=i // 2 + 1, runner=name, cpu_affinity=[3], steps=1, side_effects=1, calls=20,
                          workload="output", reporting=True, live_steps=1, archived_steps=1, azure_sdk=True,
                          cpu_seconds=0.2, elapsed_seconds=1.25)
                     for i, name in enumerate(("baseline", "rattle", "rattle", "baseline"))]
        self.save("stock", self.rows)

    def save(self, name, rows):
        (self.directory / f"{name}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))

    def test_each_candidate_sample_keeps_its_own_baseline_and_position(self):
        self.save("prior", self.rows)
        output = io.StringIO()
        paired_samples(self.directory, 2, output)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual([row["runner"] for row in rows],
                         ["stock", "candidate", "candidate", "stock", "prior", "candidate", "candidate", "prior"])
        self.assertEqual([row["baseline"] for row in rows], ["stock"] * 4 + ["prior"] * 4)
        self.assertEqual([row["order"] for row in rows], ["1", "2"] * 4)

    def test_ephemeral_export_checks_every_step_of_a_longer_job(self):
        samples = [dict(row, workload="ephemeral", steps=16, side_effects=16, live_steps=16, archived_steps=16)
                   for row in self.rows]
        self.save("stock", samples)
        self.save("prior", samples)
        output = io.StringIO()
        paired_samples(self.directory, 2, output)
        self.assertEqual([r["steps"] for r in csv.DictReader(io.StringIO(output.getvalue()))], ["16"] * 8)
        samples[0]["archived_steps"] = 15
        self.save("prior", samples)
        with self.assertRaisesRegex(ValueError, "Missing step evidence"):
            paired_samples(self.directory, 2, io.StringIO())

    def test_event_workload_keeps_the_48_step_paired_export(self):
        default_rows = [dict(row, workload="event", steps=48, side_effects=48,
                             reporting=False, azure_sdk=False)
                        for row in self.rows]
        reporting_rows = [dict(row, workload="event", steps=48, side_effects=48,
                               live_steps=48, archived_steps=48)
                          for row in self.rows]
        event_rows = default_rows + reporting_rows
        self.save("stock", event_rows)
        self.save("prior", event_rows)
        output = io.StringIO()

        paired_samples(self.directory, 2, output)

        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual(len(rows), 16)
        self.assertEqual({row["workload"] for row in rows}, {"event"})
        self.assertEqual({row["steps"] for row in rows}, {"48"})
        self.assertEqual({row["reporting"] for row in rows}, {"True", "False"})
        self.assertEqual([row["baseline"] for row in rows[:8]], ["stock"] * 8)
        self.assertEqual([row["baseline"] for row in rows[8:]], ["prior"] * 8)

    def test_reject_incomplete_or_mismatched_pairs_before_output(self):
        for change in ({"runner": "baseline"}, {"pair": 2}, {"cpu_affinity": [4]}, {"archived_steps": 0},
                       {"elapsed_seconds": math.nan}, {"cpu_seconds": -1}, {"delay_ms": 0},
                       {"ignored_continue_requests": 0}, {"live_steps": True}):
            with self.subTest(change=change):
                rows = self.rows.copy()
                rows[1] = dict(rows[1], **change)
                self.assert_invalid(rows)
        self.assert_invalid(self.rows[:-1])
        self.assert_invalid([dict(row, azure_sdk=False) for row in self.rows])

    def assert_invalid(self, rows):
        self.save("prior", rows)
        output = io.StringIO()
        with self.assertRaises(ValueError):
            paired_samples(self.directory, 2, output)
        self.assertEqual(output.getvalue(), "")


class BenchmarkSamplesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        sample = {"wall_ms": 5, "cpu_ms": 4, "peak_rss_kib": 1200}
        arms = {runner: {"samples": [sample]} for runner in RUNNERS}
        for filename, cpus in [("startup", [0]), ("startup-four", [2, 3, 4, 5])]:
            data = {"kernel": "Linux", "machine": "x86_64", "packages": {}, "cpu_affinity": cpus,
                    "warmup": 1, "samples_per_runner_and_command": 1, "commands": {"--version": arms, "--help": arms}}
            (self.directory / f"{filename}.json").write_text(json.dumps(data))
        pair = [{"runner": r, "elapsed_seconds": 1.25, "cpu_seconds": 0.05, "cpu_affinity": [3]}
                for r in ("baseline", "rattle")]
        self.jobs = {
            "checkout": [dict(r, conclusion="succeeded", checkout="action", repository_commit="commit") for r in pair],
            "jobs": [dict(r, steps=n, side_effects=n, reporting=False, calls=10) for n in (1, 16) for r in pair],
            "reporting": [dict(r, steps=n, side_effects=n, reporting=True, calls=15, live_steps=n, archived_steps=n)
                          for n in (1, 16) for r in pair],
        }

    def write_jobs(self):
        for name, jobs in self.jobs.items():
            (self.directory / f"{name}.jsonl").write_text("\n".join(map(json.dumps, jobs)))

    def test_optimizer_warms_both_arms_checks_every_run_and_balances_launch_order(self):
        compare = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))["compare_optimizer"]
        launches, verified = [], []

        def run(label, executable, count, timeout, server, cpu):
            self.assertEqual((executable, cpu), (label, 3))
            launches.append(label)
            elapsed = (99, 99, 1, 2, 4, 5)[(len(launches) - 1) % 6]
            return {"elapsed_seconds": elapsed, "cpu_seconds": 1}

        output = io.StringIO()
        with patch.dict(compare.__globals__, prepare=lambda *args: None, run_one=run,
                        verify_reporting=lambda server, workload: verified.append(workload)), redirect_stdout(output):
            compare(None, "budget", "o3", 2, 60, 3)
        self.assertEqual(launches, ["budget", "o3", "o3", "budget", "budget", "o3"] * 4)
        self.assertEqual(verified, ["steps"] * 6 + ["masking"] * 6 + ["output"] * 6)
        lines = output.getvalue().splitlines()
        self.assertEqual(sum(line.startswith("{") for line in lines), 16)
        self.assertEqual(sum("n=2 elapsed=3.000000s cpu=1.000000s" in line for line in lines), 8)

    def test_runtime_compares_two_native_builds_on_one_cpu(self):
        startup = self.directory / "startup.json"
        data = json.loads(startup.read_text())
        data["cpu_affinity"] = [3]
        startup.write_text(json.dumps(data))
        (self.directory / "startup-four.json").unlink()
        reports = self.jobs["reporting"]
        for workload in ("busy", "context", "masking", "output", "background"):
            n = 2 if workload == "background" else 1
            reports.extend(dict(row, workload=workload, steps=n, live_steps=n, archived_steps=n, side_effects=n)
                           for row in reports[:2])
        self.write_jobs()
        output = io.StringIO()
        combine(self.directory, 1, output, runtime=True)
        rows = list(csv.DictReader(io.StringIO(output.getvalue())))
        self.assertEqual(len(rows), 24)
        self.assertEqual({row["runner"] for row in rows if row["workload"] == "background"}, {"base", "candidate"})
        for bad in ({"workload": "output"}, {"side_effects": 1}, {"archived_steps": 0}, {"cpu_affinity": [1]},
                    {"delay_ms": 0}, {"delay_ms": 25, "runner": "rattle-cli"}, {"ignored_continue_requests": 0},
                    {"steps": 1, "side_effects": 1, "live_steps": 1, "archived_steps": 1}):
            with self.subTest(bad=bad):
                original = reports[-1]
                reports[-1] = original | bad
                self.write_jobs()
                with self.assertRaises(ValueError):
                    combine(self.directory, 1, io.StringIO(), runtime=True)
                reports[-1] = original
        self.write_jobs()
        data["cpu_affinity"] = [9]
        startup.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "same CPU"):
            combine(self.directory, 1, io.StringIO(), runtime=True)

    def test_warmup_order_and_units(self):
        self.write_jobs()
        source = self.directory / "startup-four.json"
        source.write_text(json.dumps(json.loads(source.read_text()) | {"warmup": 2}))
        output = io.StringIO()
        combine(self.directory, 1, output)
        rows = list(csv.reader(io.StringIO(output.getvalue())))
        self.assertEqual(len(rows), 19)
        self.assertEqual(rows[1][:4], ["version", "0", "1", "rattle"])
        self.assertEqual(rows[6][:4], ["version", "2-5", "2", "rattle"])
        self.assertEqual(rows[-2], ["checkout", "3", "1", "original", "1250.0", "50.0", "", ""])

    def test_invalid_cli_data(self):
        self.write_jobs()
        source = self.directory / "startup.json"
        original = json.loads(source.read_text())
        for change in ({"warmup": -1}, {"cpu_affinity": [1, 2]}, {"samples_per_runner_and_command": 2},
                       {"packages": {"original": {"version": "different"}}}):
            with self.subTest(change=change):
                source.write_text(json.dumps(original | change))
                with self.assertRaises(ValueError):
                    combine(self.directory, 1, io.StringIO())

    def test_invalid_trial_never_leaves_a_partial_csv(self):
        for name, change in [("checkout", {"repository_commit": "different"}), ("checkout", {"conclusion": "failed"}),
                             ("jobs", {"cpu_affinity": [4]}), ("jobs", {"cpu_seconds": float("nan")}),
                             ("jobs", {"side_effects": 0}), ("jobs", {"runner": "rattle"}),
                             ("reporting", {"live_steps": 0}), ("reporting", {"archived_steps": 0}),
                             ("jobs", {"workload": "busy"}), ("reporting", {"workload": "masking"})]:
            with self.subTest(change=change):
                original = self.jobs[name][0]
                self.jobs[name][0] = original | change
                self.write_jobs()
                output = io.StringIO()
                with self.assertRaises(ValueError):
                    combine(self.directory, 1, output)
                self.assertEqual(output.getvalue(), "")
                self.jobs[name][0] = original


class ArchiveMeasurementsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)

    def test_paired_mode_requires_even_trials_and_work_root_requires_paired_mode(self):
        main = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))["main"]
        required = ["--baseline", "base/bin/Runner.Listener", "--rattle", "candidate/bin/Runner.Listener"]
        cases = [
            (["--paired", "--trials", "0"], "--paired requires a positive --trials count"),
            (["--paired", "--trials", "3"], "--paired requires an even --trials count"),
            (["--work-root", tempfile.gettempdir()], "--work-root requires --paired"),
            (["--paired", "--azure-sdk"], "--azure-sdk requires --paired and --reporting"),
            (["--paired", "--ignore-continue"], "--ignore-continue requires --paired and --reporting"),
            (["--reporting", "--ignore-continue"], "--ignore-continue requires --paired and --reporting"),
            (["--request-delay-ms", "25"], "--request-delay-ms requires --paired and --reporting"),
            (["--paired", "--request-delay-ms", "25"], "--request-delay-ms requires --paired and --reporting"),
            (["--paired", "--reporting", "--request-delay-ms", "-1"],
             "--request-delay-ms must be from 0 to 1000 ms"),
            (["--paired", "--reporting", "--request-delay-ms", "1001"],
             "--request-delay-ms must be from 0 to 1000 ms"),
        ]
        for options, error in cases:
            with self.subTest(options=options):
                output = io.StringIO()
                with patch.object(sys, "argv", ["benchmark-runner-job.py", *required, *options]), \
                        redirect_stderr(output), self.assertRaises(SystemExit) as raised:
                    main()
                self.assertEqual(raised.exception.code, 2)
                self.assertIn(error, output.getvalue())

    def test_paired_cli_routes_each_step_count_and_resolved_work_root(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        root = self.directory.resolve()
        calls = []
        server = type("ServerState", (), {})()

        class FakeServer:
            def __init__(self, *args):
                server.handler = args[0]

            def __enter__(self):
                return server

            def __exit__(self, *args):
                return False

        argv = ["benchmark-runner-job.py", "--baseline", "base/bin/Runner.Listener", "--rattle",
                "candidate/bin/Runner.Listener", "--paired", "--trials", "4", "--steps", "1", "16",
                "--reporting", "--request-delay-ms", "25", "--work-root", str(root)]
        with patch.object(script["resource"], "setrlimit"), \
                patch.dict(script["main"].__globals__, checked_listeners=lambda *args: ("base", "rattle"), Server=FakeServer,
                           run_paired_trials=lambda *args, **kwargs: calls.append((args, kwargs))):
            for extra in ([], ["--workload", "ephemeral"]):
                with patch.object(sys, "argv", argv + extra):
                    script["main"]()
        self.assertEqual([call[0][3:5] for call in calls],
                         [(1, "steps"), (16, "steps"), (1, "ephemeral"), (16, "ephemeral")])
        self.assertTrue(all(call[0][0] is server and call[0][1:3] == ("base", "rattle") for call in calls))
        self.assertTrue(all(call[0][5:7] == (True, 4) and call[0][9] == root for call in calls))
        self.assertTrue(all(call[1]["request_delay_ms"] == 25 for call in calls))
        self.assertEqual(server.handler, script["DelayedConsole"])
        self.assertEqual(server.delay_ms, 25)

    def test_event_workload_builds_a_large_event_and_48_bash_steps(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))

        class FakeServer:
            def reset(self, steps, **options):
                self.steps = steps
                self.options = options

        server = FakeServer()
        script["prepare"](server, "event", 48, False)
        github = {entry["k"]: entry["v"] for entry in server.options["contextData"]["github"]["d"]}
        event = github["event"]["d"]

        self.assertEqual(github["repository"], "acme/demo")
        self.assertEqual(len(event), 6200)
        self.assertEqual(event[0], {"k": "item0", "v": {"t": 2, "d": [{"k": "value", "v": "0" * 80}]}})
        self.assertEqual(event[-1], {"k": "item6199", "v": {"t": 2, "d": [{"k": "value", "v": f"{6199:080d}"}]}})
        self.assertEqual(len(server.steps), 48)
        for index, step in enumerate(server.steps, 1):
            command = next(item["value"] for item in step["inputs"]["map"] if item["key"] == "script")
            with self.subTest(step=index):
                self.assertIn("${GITHUB_EVENT_PATH:?", command)
                self.assertIn("IFS= read -r first", command)
                self.assertIn("IFS= read -r second", command)
                self.assertIn("${first//[[:space:]]/} == \"{\"", command)
                self.assertIn('"item0"', command)
                self.assertIn("corrupted", command)
                self.assertEqual("VmHWM:" in command, index == 1)
                self.assertIn('> "$event_file"', command)
                self.assertIn("bench-output", command)
                self.assertIn(f'benchmark-step-{index}.out', command)

        script["prepare"](server, "context", 1, False)
        github = {entry["k"]: entry["v"] for entry in server.options["contextData"]["github"]["d"]}
        context_event = github["event"]["d"]
        self.assertEqual(len(context_event), 3200)
        self.assertEqual(context_event[-1]["v"]["d"][0]["v"], f"{3199:080d}")

    def test_event_step_rejects_stale_file_and_checks_both_peak_counters(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        steps = []
        server = type("Server", (), {"reset": lambda _, rows, **kwargs: steps.extend(rows)})()
        script["prepare"](server, "event", 48, False)
        body = next(item["value"] for item in steps[1]["inputs"]["map"] if item["key"] == "script")
        with tempfile.TemporaryDirectory() as path:
            workspace = Path(path)
            event = workspace / "event.json"
            event.write_text('{\n  "item0": {}\n}\n')
            options = {"cwd": workspace, "env": {"GITHUB_EVENT_PATH": str(event)}, "capture_output": True}
            subprocess.run(["bash", "-c", body], check=True, **options)
            self.assertNotEqual(subprocess.run(["bash", "-c", body], **options).returncode, 0)
            peaks = script["event_memory"]
            with self.assertRaises(AssertionError):
                peaks(workspace)
            counters = workspace / "bench-hwm"
            for bad in ("Runner.Worker 83\n", "Runner.Listener 70\nRunner.Worker 83\n",
                        "Runner.Worker 0\nRunner.Listener 70\n"):
                counters.write_text(bad)
                with self.assertRaises(AssertionError):
                    peaks(workspace)
            counters.write_text("Runner.Worker 83\nRunner.Listener 70\n")
            self.assertEqual(peaks(workspace), {"listener_peak_kib": 70, "worker_peak_kib": 83})

    def test_event_workload_defaults_to_48_steps_with_paired_defaults(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        main = script["main"]
        server = type("ServerState", (), {})()
        calls = []

        class FakeServer:
            def __init__(self, *_):
                pass

            def __enter__(self):
                return server

            def __exit__(self, *args):
                return False

        argv = ["benchmark-runner-job.py", "--baseline", "base/bin/Runner.Listener", "--rattle",
                "candidate/bin/Runner.Listener", "--workload", "event", "--paired"]
        with patch.object(sys, "argv", argv), patch.object(script["resource"], "setrlimit"), \
                patch.dict(main.__globals__, checked_listeners=lambda *args: ("base", "rattle"), Server=FakeServer,
                           run_paired_trials=lambda *args, **kwargs: calls.append((args, kwargs))):
            main()

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0][3:7], (48, "event", False, 2))

    def test_paired_trials_verify_both_warmups_then_emit_alternating_pairs(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        run_paired_trials = script["run_paired_trials"]
        launches, prepared, verified = [], [], []
        output = io.StringIO()

        def run_one(label, executable, step_count, timeout, server, cpu, work_root=None, *, workload):
            launches.append((label, executable))
            return {"elapsed_seconds": len(launches), "cpu_seconds": 0.25}

        progress = {"live_steps": 1, "archived_steps": 1,
                    "workflow_step_update_requests": 2, "workflow_step_records": 3}
        with patch.dict(run_paired_trials.__globals__, prepare=lambda *args: prepared.append(args), run_one=run_one,
                        verify_reporting=lambda server, workload, rattle=False: verified.append((workload, rattle)) or progress):
            run_paired_trials(type("ServerState", (), {"calls": []})(), "base", "rattle", 1, "steps", True,
                              4, 60, None, stream=output, request_delay_ms=40)

        self.assertEqual([label for label, _ in launches], [
            "baseline", "rattle", "baseline", "rattle", "rattle", "baseline", "baseline", "rattle",
            "rattle", "baseline",
        ])
        self.assertEqual(len(prepared), 10)
        self.assertEqual(verified, [("steps", label in ("rattle", "rattle-cli")) for label, _ in launches])
        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(len(rows), 8)
        self.assertEqual([row["pair"] for row in rows], [1, 1, 2, 2, 3, 3, 4, 4])
        self.assertEqual([row["runner"] for row in rows], [
            "baseline", "rattle", "rattle", "baseline", "baseline", "rattle", "rattle", "baseline",
        ])
        self.assertTrue(all(row["steps"] == 1 and row["reporting"] and row["side_effects"] == 1 for row in rows))
        self.assertTrue(all(row["workflow_step_update_requests"] == 2 and row["workflow_step_records"] == 3
                            and row["delay_ms"] == 40 for row in rows))

    def test_paired_zero_delay_is_omitted_from_jsonl(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        runner = script["run_paired_trials"]
        output = io.StringIO()

        with patch.dict(runner.__globals__, prepare=lambda *_: None,
                        run_one=lambda *_args, **_kwargs: {"elapsed_seconds": 1, "cpu_seconds": 0.5},
                        verify_reporting=lambda *_args, **_kwargs: {}):
            runner(type("ServerState", (), {"calls": []})(), "base", "rattle", 1, "steps", True,
                   2, 60, None, stream=output, request_delay_ms=0)

        rows = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertTrue(rows)
        self.assertTrue(all("delay_ms" not in row and "ignored_continue_requests" not in row for row in rows))

    def test_ignore_continue_only_for_signed_puts_and_reset_every_trial(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        runner = script["run_paired_trials"]
        handler = object.__new__(script["DelayedConsole"])
        server = handler.server = type("ServerState", (), {"calls": [], "ignore_continue": True})()
        output = io.StringIO()

        def run_one(label, *_args, **_kwargs):
            if label == "baseline":
                handler.command, handler.path = "PUT", "/log-blob?sig=test"
                self.assertTrue(handler.handle_expect_100())
            return {"elapsed_seconds": 1, "cpu_seconds": 0.5}

        with patch.dict(runner.__globals__, prepare=lambda *_: None, run_one=run_one,
                        verify_reporting=lambda *_args, **_kwargs: {}):
            runner(server, "base", "rattle", 1, "output", True, 2, 60, None, stream=output)
        self.assertEqual([json.loads(row)["ignored_continue_requests"] for row in output.getvalue().splitlines()],
                         [1, 0, 0, 1])
        with patch.object(script["LiveConsoleFixture"], "handle_expect_100") as reply:
            for handler.command, handler.path in (("POST", "/log-blob"), ("PUT", "/other")):
                handler.handle_expect_100()
            server.ignore_continue = False
            handler.command, handler.path = "PUT", "/log-blob"
            handler.handle_expect_100()
            self.assertEqual(reply.call_count, 3)

    def test_paired_sdk_protocol_applies_to_each_reset_including_warmups(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        runner = script["run_paired_trials"]
        server = type("ServerState", (), {"calls": []})()
        observed = []
        output = io.StringIO()

        def prepare(server, *_):
            server.sdk = False
            server.job_options = {"variables": {}}

        def listener(label, executable, count, timeout, server, cpu, **options):
            observed.append((server.sdk, server.job_options["variables"]["system.github.results_upload_with_sdk"]))
            return {}

        with patch.dict(runner.__globals__, prepare=prepare, run_one=listener,
                        verify_reporting=lambda *_, **__: {}):
            runner(server, "a", "b", 1, "output", True, 2, 90, None, stream=output, azure_sdk=True)
        self.assertEqual(observed, [(True, {"value": "true"})] * 6)
        self.assertEqual([json.loads(line)["azure_sdk"] for line in output.getvalue().splitlines()], [True] * 4)

    def test_run_fixture_job_passes_work_root_to_jit_config(self):
        calls = []

        class Child:
            returncode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def communicate(self, timeout):
                return "fixture complete", None

        server = type("ServerState", (), {
            "origin": "http://fixture", "errors": [],
            "calls": [("POST", "/broker/session"), ("POST", "/broker/acknowledge"),
                      ("POST", "/run/acquirejob"), ("POST", "/run/completejob"),
                      ("DELETE", "/broker/session")],
            "complete": {"conclusion": "succeeded"}, "job_options": {"resources": {"endpoints": []}},
            "archives": [],
        })()
        root = self.directory / "runner"
        root.mkdir()

        def config(origin, **options):
            calls.append((origin, options))
            return "fixture-config"

        with patch("runner_fixture.jit_config", side_effect=config), \
                patch("runner_fixture.subprocess.Popen", return_value=Child()):
            run_fixture_job(root, server, 10, "paired", work_folder="/dev/shm/runner-work")
        self.assertEqual(calls, [("http://fixture", {"github_url": None, "string_settings": False,
                                                     "work_folder": "/dev/shm/runner-work", "ephemeral": False})])

    def test_jit_config_uses_work_root_in_runner_config(self):
        jwk = {key: "AQ" for key in ("d", "e", "n", "p", "q", "dp", "dq", "qi")}
        with patch("runner_fixture.subprocess.run"), \
                patch("runner_fixture.subprocess.check_output", return_value=json.dumps(jwk)):
            config = jit_config("http://fixture", work_folder="/dev/shm/runner-work")
            temporary = jit_config("http://fixture", work_folder="/dev/shm/runner-work", ephemeral=True)
        files = json.loads(base64.b64decode(config))
        runner = json.loads(base64.b64decode(files[".runner"]))
        self.assertEqual(runner["WorkFolder"], "/dev/shm/runner-work")
        self.assertIs(runner["Ephemeral"], False)
        ephemeral = json.loads(base64.b64decode(json.loads(base64.b64decode(temporary))[".runner"]))
        self.assertEqual(ephemeral, dict(runner, Ephemeral=True))
        self.assertIs(ephemeral["DisableUpdate"], True)

    def test_work_root_is_cleaned_and_package_copy_still_uses_tmpdir(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        package = self.directory / "package"
        (package / "bin").mkdir(parents=True)
        (package / "bin" / "Runner.Listener").write_text("fixture executable")
        normal_tmp = self.directory / "normal-tmp"
        work_root = self.directory / "work-root"
        normal_tmp.mkdir()
        work_root.mkdir()
        server = type("ServerState", (), {"complete": {}, "calls": []})()
        seen = []
        fail = False

        def run_fixture_job(root, server, timeout, label, *, measure, work_folder, **kwargs):
            seen.append((Path(root), Path(work_folder)))
            with measure:
                if fail:
                    raise RuntimeError("fixture failure")
                output = Path(work_folder) / "demo" / "demo" / "benchmark-step-1.out"
                output.parent.mkdir(parents=True)
                output.write_text("1\n")
                server.complete = {"conclusion": "succeeded"}

        with patch.dict(os.environ, {"TMPDIR": str(normal_tmp)}), \
                patch.object(script["tempfile"], "tempdir", None), \
                patch.dict(script["run_one"].__globals__, run_fixture_job=run_fixture_job):
            script["run_one"]("baseline", package / "bin" / "Runner.Listener", 1, 10, server, None,
                              work_root=work_root)
            self.assertFalse(any(work_root.iterdir()))
            fail = True
            with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                script["run_one"]("baseline", package / "bin" / "Runner.Listener", 1, 10, server, None,
                                  work_root=work_root)
            self.assertFalse(any(work_root.iterdir()))

        self.assertEqual(len(seen), 2)
        self.assertTrue(all(root.is_relative_to(normal_tmp) for root, _ in seen))
        self.assertTrue(all(work.is_relative_to(work_root) and work.is_absolute() for _, work in seen))

    def test_ephemeral_benchmark_checks_the_installation_after_success(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        package = self.directory / "test-package"
        (package / "bin").mkdir(parents=True)
        listener = package / "bin" / "Runner.Listener"
        listener.touch()

        def installed(root, server, timeout, label, **options):
            self.assertIs(options["ephemeral"], True)
            (root / ".runner-rattle").mkdir()
            server.complete = {"conclusion": "succeeded"}

        with patch.dict(script["run_one"].__globals__, run_fixture_job=installed):
            with self.assertRaisesRegex(AssertionError, "left an installation"):
                script["run_one"]("rattle", listener, 1, 10, type("Server", (), {})(), None, workload="ephemeral")

    def test_curl_comparison_balances_orders_and_preserves_regular_sampling(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        order = script["trial_order"]
        expected = [("rattle", "new"), ("baseline", "old")] * 10
        random.Random(339 + 8).shuffle(expected)
        self.assertEqual(list(order("old", "new", 8, 10, False)), expected)

        trials = list(order("old", "new", 8, 13, True))
        arms = [("baseline", "old"), ("rattle", "new"), ("rattle-cli", "new")]
        self.assertEqual(len(trials), 39)
        for start in (0, 18):
            self.assertCountEqual([tuple(trials[i:i + 3]) for i in range(start, start + 18, 3)],
                                  itertools.permutations(arms))
        self.assertCountEqual(trials[-3:], arms)

    def test_burst_requires_redaction_order_and_cardinality(self):
        script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        verify = script["verify_burst"]
        rows = b"".join(f"2026-01-01T00:00:00Z row {i}: token=*** visible\n".encode() for i in range(12000))
        verify(rows, "masking")
        for damaged in (
            rows.replace(b"row 1:", b"row 0:"),
            rows.replace(b"row 1:", b"row X:").replace(b"row 2:", b"row 1:").replace(b"row X:", b"row 2:"),
            rows.replace(b"token=***", b"token=partial", 1),
            rows.split(b"row 11999:")[0],
            rows + b"row 12000: token=*** visible\n",
            rows + b"val-001-SPECIAL\n",
        ):
            with self.assertRaises(AssertionError):
                verify(damaged, "masking")


class ReportingVerificationTests(unittest.TestCase):
    def setUp(self):
        self.script = runpy.run_path(str(Path(__file__).with_name("benchmark-runner-job.py")))
        self.step = self.script["wire_step"](1)
        self.step_id = self.step["id"]
        self.marker = "bench-output-000001"

    def server(self, updates):
        class Connected:
            def is_set(self):
                return True

        return type("ReportingServer", (), {
            "calls": [("POST", self.script["WORKFLOW_STEPS_UPDATE"]),
                      ("POST", self.script["WORKFLOW_STEPS_UPDATE"]), ("GET", "/console-feed")],
            "step_updates": updates,
            "feed_connected": Connected(),
            "feed_messages": [{"stepId": self.step_id, "value": [self.marker]}],
            "log_metadata": [None, self.step_id],
            "signed_uploads": {},
            "blocks": {},
            "sealed": set(),
            "log_blobs": {None: self.marker.encode(), self.step_id: self.marker.encode()},
            "steps": [self.step],
        })()

    def test_console_tail_needs_an_observed_close_on_one_connection(self):
        verify = self.script["verify_reporting"]
        server = self.server([{"external_id": self.step_id, "status": 6}])
        server.console_tail_ms = None
        self.assertNotIn("console_tail_ms", verify(server, "ephemeral"))
        for delay in (0.0, 2.125):
            server.console_tail_ms = delay
            self.assertEqual(verify(server, "ephemeral")["console_tail_ms"], delay)
        self.assertNotIn("console_tail_ms", verify(server, "steps"))
        server.calls.append(("GET", "/console-feed"))
        self.assertNotIn("console_tail_ms", verify(server, "ephemeral"))

    def test_registration_probes_must_reach_both_archives_and_live_output_masked(self):
        verify = self.script["verify_reporting"]
        server = self.server([{"external_id": self.step_id, "status": 6}])
        lines = [self.marker] + [f"row {i}: token=*** visible" for i in range(3)]
        good = "\n".join(lines).encode()
        server.log_blobs = {None: good, self.step_id: good}
        server.feed_messages[0]["value"] = lines
        verify(server, "mask-setup")
        for damaged in (lines[:-1], lines + ["val-1999-SPECIAL"], [*lines[:2], *reversed(lines[2:])]):
            for key in server.log_blobs:
                with self.subTest(archive=key), self.assertRaises(AssertionError):
                    server.log_blobs[key] = "\n".join(damaged).encode()
                    verify(server, "mask-setup")
                server.log_blobs[key] = good
            with self.assertRaises(AssertionError):
                server.feed_messages[0]["value"] = damaged
                verify(server, "mask-setup")
            server.feed_messages[0]["value"] = lines

    def test_reporting_counts_requests_and_flattened_records(self):
        updates = [
            {"external_id": self.step_id, "status": 5},
            {"external_id": self.step_id, "status": 3},
            {"external_id": self.step_id, "status": 6},
        ]
        details = self.script["verify_reporting"](self.server(updates), rattle=True)
        self.assertEqual(details["workflow_step_update_requests"], 2)
        self.assertEqual(details["workflow_step_records"], 3)
        self.assertEqual(details["live_steps"], 1)
        self.assertEqual(details["archived_steps"], 1)

    def test_rattle_requires_exactly_one_start_and_completion_per_top_level_step(self):
        start = {"external_id": self.step_id, "status": 3}
        complete = {"external_id": self.step_id, "status": 6}
        valid = [{"external_id": self.step_id, "status": 5}, start, complete]
        self.script["verify_reporting"](self.server(valid), rattle=True)
        for updates in ([complete], [complete, start], [start, start, complete], [start], [start, complete, complete]):
            with self.subTest(updates=[record["status"] for record in updates]):
                with self.assertRaisesRegex(AssertionError, "one start and completion"):
                    self.script["verify_reporting"](self.server(updates), rattle=True)

    def test_stock_allows_pending_rows_and_coalesced_progress(self):
        # Stock can leave a pending row and coalesce away a distinct start event.
        updates = [{"external_id": self.step_id, "status": 5}, {"external_id": self.step_id, "status": 6}]
        details = self.script["verify_reporting"](self.server(updates), rattle=False)
        self.assertEqual(details["workflow_step_records"], 2)


class PublishedMeasurementsTests(unittest.TestCase):
    def test_mask_index_comparisons_match_published_results(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        chart = (docs / "res/runner-mask-registration.svg").read_text()
        for arm, name in (("stock", "GitHub v2.339.0"), ("prior", "Rattle 72d6c8d7")):
            path = docs / f"res/runner-mask-{arm}.jsonl"
            samples = list(map(json.loads, path.read_text().splitlines()))
            self.assertEqual(len(samples), 36)
            for workload, job in (("mask-setup", "2,000 masks"), ("masking", "12,000 masked lines"),
                                  ("steps", "One Bash step")):
                rows = [row for row in samples if row.get("workload", "steps") == workload]
                self.assertEqual([r["runner"] for r in rows], ["baseline", "rattle", "rattle", "baseline"] * 3)
                for index, row in enumerate(rows):
                    self.assertEqual(row["pair"], index // 2 + 1)
                    self.assertEqual(row["cpu_affinity"], [14])
                    self.assertTrue(row["reporting"])
                    self.assertNotIn("delay_ms", row)
                    self.assertNotIn("azure_sdk", row)
                    for field in ("steps", "side_effects", "live_steps", "archived_steps"):
                        self.assertEqual(row[field], 1)
                    if arm == "prior" or row["runner"] == "rattle":
                        self.assertEqual(row["workflow_step_records"], 4)
                        self.assertEqual(row["workflow_step_update_requests"], 3)
                a, b = ([r for r in rows if r["runner"] == label] for label in ("baseline", "rattle"))
                old, new = (median(r["cpu_seconds"] for r in group) for group in (a, b))
                wall = " → ".join(f"{median(r['elapsed_seconds'] for r in group):.3f}" for group in (a, b))
                wins = sum(y["cpu_seconds"] < x["cpu_seconds"] for x, y in zip(a, b))
                self.assertIn(f"| {name} | {job} | {old:.3f} | {new:.3f} | {new/old-1:+.1%} | {wins}/6 | {wall} |",
                              report)
                self.assertIn(f"{name}, {job}. Baseline {old:.3f} s, Rattle {new:.3f} s.", chart)
                for value in (f"{old:.3f}", f"{new:.3f}", f"{new/old-1:+.1%}"):
                    self.assertIn(f">{value}</text>", chart)

    def test_signed_upload_modes_reproduce_the_table_and_chart(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        chart = (docs / "res/runner-upload-continue.svg").read_text()
        for arm, baseline in (("stock", "GitHub v2.339.0"), ("prior", "Rattle cc522bdb"),
                              ("direct", "Rattle cc522bdb")):
            path = docs / f"res/runner-upload-{arm}.jsonl"
            samples = list(map(json.loads, path.read_text().splitlines()))
            self.assertEqual(len(samples), 24)
            for silent, mode in ((False, "Normal replies"), (True, "No interim 100")):
                rows = [row for row in samples if ("ignored_continue_requests" in row) == silent]
                self.assertEqual([r["runner"] for r in rows], ["baseline", "rattle", "rattle", "baseline"] * 3)
                for index, row in enumerate(rows):
                    self.assertEqual(row["pair"], index // 2 + 1)
                    self.assertEqual(row["cpu_affinity"], [14])
                    self.assertTrue(row["reporting"])
                    self.assertIs(row.get("azure_sdk", False), arm != "direct")
                    self.assertEqual(row["workload"], "output")
                    self.assertNotIn("delay_ms", row)
                    for field in ("steps", "side_effects", "live_steps", "archived_steps"):
                        self.assertEqual(row[field], 1)
                    if row["runner"] == "rattle" or arm != "stock":
                        self.assertEqual(row["workflow_step_records"], 4)
                        self.assertEqual(row["workflow_step_update_requests"], 3)
                    if silent:
                        expected = 8 if arm != "stock" and row["runner"] == "baseline" else 0
                        self.assertEqual(row["ignored_continue_requests"], expected)
                old, new = ([r["elapsed_seconds"] for r in rows if r["runner"] == label]
                            for label in ("baseline", "rattle"))
                a, b = median(old), median(new)
                wins = sum(y < x for x, y in zip(old, new))
                cpu = " → ".join(f"{median(r['cpu_seconds'] for r in rows if r['runner'] == label):.3f}"
                                 for label in ("baseline", "rattle"))
                self.assertIn(f"| {baseline} | {mode} | {a:.3f} | {b:.3f} | {cpu} | {wins}/6 |", report)
                if arm == "direct":
                    continue  # The chart compares SDK uploads only.
                self.assertIn(f"{baseline}, {mode}. Baseline {a:.3f} s, Rattle {b:.3f} s.", chart)
                for label in (f"{a:.3f}", f"{b:.3f}", f"{b / a - 1:+.1%}"):
                    self.assertIn(f">{label}</text>", chart)

    def test_packaged_runner_against_stock(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        chart = (docs / "res/runner-results-release.svg").read_text()
        groups = {}
        for line in (docs / "res/runner-results-release.jsonl").read_text().splitlines():
            row = json.loads(line)
            count = row["steps"]
            groups.setdefault((count, row.get("delay_ms", 0)), []).append(row)
            self.assertEqual(row.get("workload", "steps"), "ephemeral" if count == 1 else "steps")
            self.assertTrue(row["reporting"])
            self.assertEqual(row["cpu_affinity"], [14])
            for field in ("side_effects", "live_steps", "archived_steps"):
                self.assertEqual(row[field], count)
            if row["runner"] == "rattle":
                self.assertEqual(row["workflow_step_records"], 2 * count + 2)
                self.assertEqual(row["workflow_step_update_requests"], count + 2)
        self.assertEqual(set(groups), {(1, 0), (1, 25), (16, 0), (16, 25)})
        for (count, delay), rows in groups.items():
            self.assertEqual([r["runner"] for r in rows], ["baseline", "rattle", "rattle", "baseline"] * 3)
            self.assertEqual([r["pair"] for r in rows], [i // 2 + 1 for i in range(12)])
            arms = [[r for r in rows if r["runner"] == label] for label in ("baseline", "rattle")]
            cells = [str(count), str(delay)]
            for key in ("elapsed_seconds", "cpu_seconds"):
                cells.append(" → ".join(f"{median(r[key] for r in arm):.3f}" for arm in arms))
            wins = sum(b["elapsed_seconds"] < a["elapsed_seconds"] for a, b in zip(*arms))
            self.assertIn("| " + " | ".join(cells) + f" | {wins}/6 |", report)
            stock, rattle = (median(r["elapsed_seconds"] for r in arm) for arm in arms)
            step_label = "step" if count == 1 else "steps"
            self.assertIn(f"{count} {step_label}, {delay} ms delay. GitHub {stock:.3f} s, Rattle {rattle:.3f} s.", chart)
            for label in (f"{stock:.3f}", f"{rattle:.3f}", f"{1 - rattle / stock:.1%}"):
                self.assertIn(f">{label}</text>", chart)

    def test_setup_pairing_keeps_all_progress_and_reproduces_both_timing_rounds(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        rows = list(map(json.loads, (docs / "res/runner-setup-progress.jsonl").read_text().splitlines()))
        self.assertEqual(len(rows), 240)

        def scenario(row):
            registration = "Ephemeral" if row.get("workload") == "ephemeral" else "Saved"
            return registration, row["steps"], row.get("delay_ms", 0), "setup_to_start_ms" in row

        table = []
        for (registration, count, delay, traced), group in itertools.groupby(rows, scenario):
            samples = list(group)
            pairs = len(samples) // 2
            self.assertEqual([r["runner"] for r in samples], ["baseline", "rattle", "rattle", "baseline"] * (pairs // 2))
            for index, row in enumerate(samples):
                self.assertEqual(row["pair"], index // 2 + 1)
                self.assertTrue(row["reporting"])
                self.assertEqual(row["cpu_affinity"], [14])
                for field in ("side_effects", "live_steps", "archived_steps"):
                    self.assertEqual(row[field], count)
                self.assertEqual(row["workflow_step_records"], 2 * count + 2)
                self.assertEqual(row["workflow_step_update_requests"], count + (3 if row["runner"] == "baseline" else 2))
            arms = [[r for r in samples if r["runner"] == label] for label in ("baseline", "rattle")]
            for previous, updated in zip(*arms):
                self.assertEqual(previous["calls"], updated["calls"] + 1)
            wins = sum(b["elapsed_seconds"] < a["elapsed_seconds"] for a, b in zip(*arms))
            elapsed = " → ".join(f"{median(r['elapsed_seconds'] for r in arm) * 1000:.1f}" for arm in arms)
            interval = " → ".join(f"{median(r['setup_to_start_ms'] for r in arm):.1f}" for arm in arms) if traced else "—"
            table.append(f"| {registration} | {count} | {delay} | {elapsed} | {interval} | {wins}/{pairs} |")
        self.assertEqual(len(table), 8)
        start = report.index("## Setup and first step")
        self.assertEqual(table, [line for line in report[start:report.index("## Results console startup")]
                                 if line.startswith(("| Ephemeral |", "| Saved |"))])

    def test_console_shutdown_samples_reproduce_the_timing_table(self):
        self.check_console_table("runner-console-drain", [(0, 32), (25, 16)])

    def test_console_startup_samples_reproduce_both_timing_runs(self):
        self.check_console_table("runner-console-startup", [(0, 24), (25, 24), (25, 24), (0, 24)], show_wins=True)

    def check_console_table(self, name, groups, *, show_wins=False):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        rows = list(map(json.loads, (docs / "res" / f"{name}.jsonl").read_text().splitlines()))
        self.assertEqual(len(rows), 2 * sum(pairs for _, pairs in groups))
        offset = 0
        for delay, pairs in groups:
            runs = rows[offset:offset + 2 * pairs]
            offset += len(runs)
            self.assertEqual([r["runner"] for r in runs], ["baseline", "rattle", "rattle", "baseline"] * (pairs // 2))
            for i, row in enumerate(runs):
                self.assertEqual(row.get("delay_ms", 0), delay)
                self.assertEqual(row["pair"], i // 2 + 1)
                self.assertEqual(row["workload"], "ephemeral")
                self.assertTrue(row["reporting"])
                self.assertEqual(row["cpu_affinity"], [14])
                for field in ("steps", "side_effects", "live_steps", "archived_steps"):
                    self.assertEqual(row[field], 1)
                self.assertEqual(row["calls"], 19)
                self.assertEqual(row["workflow_step_update_requests"], 4)
                self.assertEqual(row["workflow_step_records"], 4)
                self.assertTrue(0 <= row["console_tail_ms"] <= 1000 * row["elapsed_seconds"])
            cells = [str(delay), str(pairs)]
            for metric, p90 in (("elapsed_seconds", False), ("elapsed_seconds", True),
                                ("cpu_seconds", False), ("console_tail_ms", True)):
                values = []
                for label in ("baseline", "rattle"):
                    scale = 1 if metric.endswith("_ms") else 1000
                    samples = sorted(r[metric] * scale for r in runs if r["runner"] == label)
                    value = samples[math.ceil(0.9 * pairs) - 1] if p90 else median(samples)
                    values.append(f"{value:.1f}")
                cells.append(" → ".join(values))
            if show_wins:
                before, after = [[r["elapsed_seconds"] for r in runs if r["runner"] == label]
                                 for label in ("baseline", "rattle")]
                cells.append(f"{sum(b < a for a, b in zip(before, after))}/{pairs}")
            self.assertIn("| " + " | ".join(cells) + " |", report)

    def test_jit_import_samples_check_live_and_archived_work(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        data = (docs / "res/runner-jit-import.jsonl").read_text().splitlines()
        rows = [json.loads(line) for line in data]
        self.assertEqual(len(rows), 48)
        for group, label in (("stock", "GitHub v2.339.0"), ("temporary", "Rattle before the sync change"),
                             ("persistent", "Rattle before both changes")):
            runs = [r for r in rows if r["comparison"] == group]
            self.assertEqual([r["runner"] for r in runs], ["baseline", "rattle", "rattle", "baseline"] * 4)
            for i, row in enumerate(runs):
                self.assertTrue(row["reporting"])
                self.assertEqual(row["cpu_affinity"], [14])
                self.assertEqual(row["pair"], i // 2 + 1)
                self.assertEqual(row.get("workload", "steps"), "steps" if group == "persistent" else "ephemeral")
                for field in ("steps", "side_effects", "live_steps", "archived_steps"):
                    self.assertEqual(row[field], 1)
            arms = [[r for r in runs if r["runner"] == key] for key in ("baseline", "rattle")]
            cells = [label, "Saved" if group == "persistent" else "Ephemeral"]
            for metric in ("elapsed_seconds", "cpu_seconds"):
                cells.append(" → ".join(f"{median(r[metric] for r in arm):.3f}" for arm in arms))
            wins = sum(b["elapsed_seconds"] < a["elapsed_seconds"] for a, b in zip(*arms, strict=True))
            self.assertIn("| " + " | ".join([*cells, f"{wins}/8"]) + " |", report)

    def test_event_measurements_match_the_release_comparisons(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        groups = {}
        for line in (docs / "res/runner-event.jsonl").read_text().splitlines():
            row = json.loads(line)
            steps = row["steps"]
            groups.setdefault((row["comparison"], steps), []).append(row)
            self.assertEqual(row["side_effects"], steps)
            self.assertEqual(row["cpu_affinity"], [14])
            self.assertEqual(row["reporting"], steps == 1)
            if steps == 48:
                self.assertEqual(row["workload"], "event")
                self.assertAlmostEqual(row["cpu_seconds"], row["system_seconds"] + row["user_seconds"], places=5)
                for metric in ("listener_peak_kib", "worker_peak_kib"):
                    self.assertGreater(row[metric], 0)
            else:
                self.assertEqual((row["live_steps"], row["archived_steps"], row["workflow_step_records"]), (1, 1, 4))
        self.assertEqual(set(groups), {("stock", 48), ("previous", 48), ("previous", 1)})
        for (reference, count), rows in groups.items():
            self.assertEqual([r["runner"] for r in rows], ["baseline", "rattle", "rattle", "baseline"] * 3)
            self.assertEqual([r["pair"] for r in rows], [i // 2 + 1 for i in range(12)])
            arms = [[r for r in rows if r["runner"] == runner] for runner in ("baseline", "rattle")]
            cells = ["GitHub v2.339.0" if reference == "stock" else "Previous Rattle", str(count)]
            for metric in ("elapsed_seconds", "cpu_seconds"):
                cells.append(" → ".join(f"{median(r[metric] for r in arm):.3f}" for arm in arms))
            for metric in ("listener_peak_kib", "worker_peak_kib"):
                cells.append(" → ".join(f"{median(r[metric] for r in arm) / 1024:.1f}" for arm in arms)
                             if count == 48 else "—")
            wins = sum(b["elapsed_seconds"] < a["elapsed_seconds"] for a, b in zip(*arms, strict=True))
            self.assertIn("| " + " | ".join([*cells, f"{wins}/6"]) + " |", report)

    def test_progress_samples_retain_step_events_and_match_the_report(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        groups = {}
        for line in (docs / "res/runner-progress.jsonl").read_text().splitlines():
            row = json.loads(line)
            count = row["steps"]
            key = row["comparison"], row.get("delay_ms", 0), count
            groups.setdefault(key, []).append(row)
            self.assertTrue(row["reporting"])
            self.assertEqual(row["cpu_affinity"], [14])
            for field in ("side_effects", "live_steps", "archived_steps"):
                self.assertEqual(row[field], count)
            if row["runner"] == "rattle" or row["comparison"] == "previous":
                records = 2 * count + 2
                requests = count + 3 if row["runner"] == "rattle" else records
                self.assertEqual(row["workflow_step_records"], records)
                self.assertEqual(row["workflow_step_update_requests"], requests)
        self.assertEqual(set(groups), {("previous", 0, 1), ("previous", 0, 16), ("previous", 25, 16),
                                       ("stock", 0, 16), ("stock", 25, 16)})
        for (reference, delay, count), rows in groups.items():
            self.assertEqual([r["runner"] for r in rows], ["baseline", "rattle", "rattle", "baseline"] * 3)
            self.assertEqual([r["pair"] for r in rows], [i // 2 + 1 for i in range(12)])
            before, after = ([r["elapsed_seconds"] for r in rows if r["runner"] == runner]
                             for runner in ("baseline", "rattle"))
            wins = sum(a < b for a, b in zip(after, before, strict=True))
            name = "GitHub v2.339.0" if reference == "stock" else "Rattle separate"
            self.assertIn(f"| {name} | {count} | {delay} ms | {median(before):.3f} | "
                          f"{median(after):.3f} | {wins}/6 |", report)

    def test_transport_traces_match_published_timings(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        data = (docs / "res/runner-rattle-transport.jsonl").read_text().splitlines()
        samples = [json.loads(line) for line in data]
        names = {"baseline": "Baseline", "rattle": "Candidate", "rattle-cli": "Candidate with command-line curl"}
        self.assertEqual(len(samples), 18)
        self.assertCountEqual([tuple(r["runner"] for r in samples[i:i + 3]) for i in range(0, 18, 3)],
                              itertools.permutations(names))
        for row in samples:
            self.assertTrue(row["reporting"])
            self.assertEqual((row["delay_ms"], row["calls"]), (25, 55))
            for key in ("steps", "live_steps", "archived_steps", "side_effects"):
                self.assertEqual(row[key], 8)
        for key, label in names.items():
            runs = [r for r in samples if r["runner"] == key]
            wall = [r["elapsed_seconds"] for r in runs]
            cpu = median(r["cpu_seconds"] for r in runs)
            self.assertIn(f"| {label} | {median(wall):.3f} ({min(wall):.3f}–{max(wall):.3f}) | {cpu:.3f} |", report)

    def read_samples(self, filename):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        samples = {}
        with (docs / "res" / filename).open(newline="") as source:
            reader = csv.DictReader(source)
            self.assertEqual(tuple(reader.fieldnames), HEADER)
            for row in reader:
                group = samples.setdefault((row["workload"], row["cpu_affinity"]), [])
                self.assertEqual(int(row["order"]), len(group) + 1)
                group.append(row)
        return report, samples

    def test_native_build_comparison_matches_committed_samples(self):
        report, samples = self.read_samples("runner-rattle-speed.csv")
        names = {"bash-1": "One Bash step", "bash-16": "16 Bash steps",
                 "report-1": "One step with reporting", "report-16": "16 steps with reporting",
                 "busy": "Wait for a busy worker", "context": "300 expression lookups",
                 "masking": "12,000 masked lines", "output": "88,000 output lines",
                 "background": "96,000 background lines", "checkout": "Checkout and cleanup"}
        self.assertEqual({name for name, _ in samples}, set(names) | {"help", "version"})
        self.assertEqual(len({cpu for _, cpu in samples}), 1)
        for (name, cpu), rows in samples.items():
            self.assertTrue(cpu.isdecimal())
            cli = name not in names
            count = 80 if cli else 10
            arms = [[r for r in rows if r["runner"] == label] for label in ("base", "candidate")]
            self.assertEqual([len(rows), *map(len, arms)], [2 * count, count, count])
            for row in rows:
                if not cli and name != "checkout":
                    self.assertGreater(int(row["http_calls"]), 0)
            unit = 1 if cli else 1000
            wall = [[float(r["wall_ms"]) / unit for r in arm] for arm in arms]
            cpu_ms = [median(float(r["cpu_ms"]) for r in arm) for arm in arms]
            if cli:
                rss = [median(int(r["peak_rss_kib"]) for r in arm) for arm in arms]
                cells = [f"`--{name}`", *(f"{median(v):.2f} / {sorted(v)[math.ceil(0.95 * count) - 1]:.2f}" for v in wall),
                         " / ".join(f"{m:.2f}" for m in cpu_ms), " / ".join(f"{m / 1024:.2f}" for m in rss)]
            else:
                cells = [names[name], *(f"{median(v):.3f} ({min(v):.3f}–{max(v):.3f})" for v in wall),
                         f"{median(wall[0]) / median(wall[1]):.2f}×",
                         " / ".join(f"{m / 1000:.3f}" for m in cpu_ms)]
            self.assertIn("| " + " | ".join(cells) + " |", report)

    def test_tables_match_committed_samples(self):
        report, samples = self.read_samples("runner-rattle-samples.csv")
        titles = {"bash-1": "One Bash step", "bash-16": "16 Bash steps", "report-1": "One Bash step with reporting",
                  "report-16": "16 Bash steps with reporting", "checkout": "Checkout, verification and post step"}
        job_cpus = {cpu for name, cpu in samples if name in titles}
        cli_cpus = {cpu for name, cpu in samples if name == "version"}
        self.assertEqual((len(job_cpus), len(cli_cpus)), (1, 2))
        expected = {(name, cpu) for name in titles for cpu in job_cpus}
        expected.update((name, cpu) for name in ("version", "help") for cpu in cli_cpus)
        self.assertEqual(samples.keys(), expected)
        for (name, cpu), rows in samples.items():
            n = 10 if name in titles else (80 if cpu.isdecimal() else 40)
            self.assertEqual(len(rows), 2 * n)

            def values(metric, scale=1):
                return [[float(row[metric]) / scale for row in rows if row["runner"] == r] for r in RUNNERS]

            left, right = values("wall_ms", 1000 if name in titles else 1)
            self.assertEqual((len(left), len(right)), (n, n))
            if name in titles:
                cells = [titles[name], *(f"{median(v):.2f} ({min(v):.2f}–{max(v):.2f})" for v in (left, right)),
                         f"{median(left) / median(right):.2f}×", " / ".join(f"{median(v):.2f}" for v in values("cpu_ms", 1000))]
            else:
                cells = [cpu.replace("-", "–"), f"`--{name}`",
                         *(f"{median(v):.2f} / {sorted(v)[math.ceil(0.95 * n) - 1]:.2f}" for v in (left, right)),
                         " / ".join(f"{median(v):.2f}" for v in values("cpu_ms")),
                         " / ".join(f"{median(v):.2f}" for v in values("peak_rss_kib", 1024))]
            self.assertIn("| " + " | ".join(cells) + " |", report)
