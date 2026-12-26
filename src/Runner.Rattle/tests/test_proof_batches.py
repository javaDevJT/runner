"""The proof suites may reuse output paths, never a case verdict."""

from collections import Counter
from itertools import zip_longest
from operator import itemgetter
import unittest
from unittest.mock import patch

from proof_batches import batches, select_shard
import proof_negative
from proof_inventory import Mutation


class ProofBatchTests(unittest.TestCase):
    def test_reused_package_numbers_have_one_library(self):
        cases = [(library, n) for n in range(53)
                 for library, count in enumerate((2, 53, 8, 1, 14, 9, 16)) if n < count]
        rounds = list(batches(cases, lambda case: case[0]))
        self.assertEqual(len(rounds), 12)
        self.assertEqual(Counter(case for batch in rounds for case in batch), Counter(cases))
        slots = {}
        for batch in rounds:
            self.assertTrue(batch)
            for slot, (library, _) in enumerate(batch):
                self.assertEqual(slots.setdefault(slot, library), library)
        self.assertEqual(len(slots), 1 + 5 + 1 + 1 + 2 + 1 + 2)

    def test_small_suites_and_repeated_inputs(self):
        self.assertEqual(list(batches([], str)), [])
        self.assertEqual(list(batches(["a", "b", "a"], str)), [["a", "b"], ["a"]])

    def test_shards_cover_every_case_once_and_keep_bazel_slots_together(self):
        cases = [(library, n) for library, count in enumerate((1, 25, 7, 120, 2, 14))
                 for n in range(count)]
        key = itemgetter(0)
        self.assertEqual(select_shard(cases, key, None), cases)
        slots = list(zip_longest(*batches(cases, key)))
        for count in (1, 2, 3, 4, 7):
            with self.subTest(count=count):
                shards = []
                for index in range(count):
                    selected = select_shard(cases, key, (index, count))
                    shards.append([case for batch in batches(selected, key) for case in batch])
                self.assertEqual(Counter(case for shard in shards for case in shard), Counter(cases))
                self.assertTrue(all(shards))
                for slot in slots:
                    self.assertTrue(any(set(slot) - {None} <= set(shard) for shard in shards))
                sizes = list(map(len, shards))
                self.assertLessEqual(max(sizes) - min(sizes), 12)

    def test_invalid_or_empty_shard_is_an_error(self):
        for shard in ((-1, 2), (2, 2), (0, 0), (0, -1), (0, 3), (2, 3)):
            with self.subTest(shard=shard), self.assertRaises(ValueError):
                select_shard(["a", "a", "b"], str, shard)

    def test_protocol_columns_prefer_workers_with_their_prerequisites(self):
        # Alternating columns would build both shared prerequisites twice.
        dependencies = {"a": {"x"}, "b": {"y"}, "c": {"y"}, "d": {"x"}}
        cases = [(name, n) for name in dependencies for n in range(12)]
        shards = [select_shard(cases, itemgetter(0), (i, 2), dependencies.get) for i in range(2)]
        self.assertEqual([{name for name, _ in shard} for shard in shards], [{"a", "d"}, {"b", "c"}])
        self.assertEqual(Counter(case for shard in shards for case in shard), Counter(cases))

    def test_shared_dependencies_cannot_starve_a_worker_or_split_a_slot(self):
        cases = [(name, n) for name, size in enumerate((36, 5, 1, 16, 2)) for n in range(size)]
        key = itemgetter(0)
        slots = list(zip_longest(*batches(cases, key)))
        for count in (1, 3, 4, len(slots)):
            with self.subTest(count=count):
                shards = [select_shard(cases, key, (i, count), lambda _: set(range(100))) for i in range(count)]
                self.assertTrue(all(shards))
                self.assertEqual(Counter(case for s in shards for b in batches(s, key) for case in b), Counter(cases))
                for slot in slots:
                    self.assertTrue(any(set(slot) - {None} <= set(shard) for shard in shards))

    def test_later_failure_stops_the_suite(self):
        cases = [Mutation("policy", str(n), "yes", "no", "return") for n in range(3)]
        with patch.object(proof_negative, "inventory", return_value=cases), \
                patch.object(proof_negative, "exercise", side_effect=[None, ValueError("missing")]) as run:
            with self.assertRaisesRegex(ValueError, "missing"):
                proof_negative.run("bazel", [])
            self.assertEqual([call.args[2] for call in run.call_args_list], [[cases[0]], [cases[1]]])
