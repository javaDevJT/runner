import csv
from contextlib import redirect_stdout
import io
import itertools
import json
import math
from pathlib import Path
import random
import runpy
from statistics import median
import tempfile
import unittest
from unittest.mock import patch

from runner_benchmark_samples import HEADER, RUNNERS, combine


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
                    {"delay_ms": 0}, {"delay_ms": 25, "runner": "rattle-cli"},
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


class PublishedMeasurementsTests(unittest.TestCase):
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
