"""The proof suites may reuse output paths, never a case verdict."""

from collections import Counter
import unittest
from unittest.mock import patch

from proof_batches import batches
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

    def test_later_failure_stops_the_suite(self):
        cases = [Mutation("policy", str(n), "yes", "no", "return") for n in range(3)]
        with patch.object(proof_negative, "inventory", return_value=cases), \
                patch.object(proof_negative, "exercise", side_effect=[None, ValueError("missing")]) as run:
            with self.assertRaisesRegex(ValueError, "missing"):
                proof_negative.run("bazel", [])
            self.assertEqual([call.args[2] for call in run.call_args_list], [[cases[0]], [cases[1]]])
