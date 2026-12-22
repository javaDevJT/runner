import csv
import io
import json
import math
from pathlib import Path
from statistics import median
import tempfile
import unittest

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
                             ("reporting", {"live_steps": 0}), ("reporting", {"archived_steps": 0})]:
            with self.subTest(change=change):
                original = self.jobs[name][0]
                self.jobs[name][0] = original | change
                self.write_jobs()
                output = io.StringIO()
                with self.assertRaises(ValueError):
                    combine(self.directory, 1, output)
                self.assertEqual(output.getvalue(), "")
                self.jobs[name][0] = original


class PublishedMeasurementsTests(unittest.TestCase):
    def test_tables_match_committed_samples(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        report = (docs / "runner-rattle-benchmarks.md").read_text().splitlines()
        samples = {}
        with (docs / "res/runner-rattle-samples.csv").open(newline="") as source:
            reader = csv.DictReader(source)
            self.assertEqual(tuple(reader.fieldnames), HEADER)
            for row in reader:
                group = samples.setdefault((row["workload"], row["cpu_affinity"]), [])
                self.assertEqual(int(row["order"]), len(group) + 1)
                group.append(row)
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
