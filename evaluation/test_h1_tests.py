"""Regression checks for exact paired pass-rate comparisons."""
import json
import unittest
from itertools import product
from pathlib import Path

from h1_tests import h1_analysis, wilcoxon_signed_rank


def analyze_counts(pairs):
    rows = []
    for task, (a, b) in enumerate(pairs):
        for system, (count, total) in (("A", a), ("B", b)):
            rows.extend({"taskId": task, "system": system, "ragCondition": "with_rag",
                         "passed": i < count} for i in range(total))
    return h1_analysis(rows, "A", "B")


class SignedRankTests(unittest.TestCase):
    def test_thirds_and_fifths_receive_midranks(self):
        for n in (3, 5):
            with self.subTest(n=n):
                report = analyze_counts([((1, n), (0, n)), ((n - 1, n), (n, n))])
                self.assertEqual(report["wilcoxon"], {"n": 2, "w_plus": 1.5,
                                                      "w_minus": 1.5, "p_value": 1.0})
                self.assertEqual(json.loads(json.dumps(report)), report)

    def test_unequal_denominators_and_zero_differences(self):
        report = analyze_counts([((1, 2), (1, 6)), ((2, 3), (1, 1)), ((2, 4), (1, 2))])
        self.assertEqual(report["wilcoxon"]["n"], 2)
        self.assertEqual(report["wilcoxon"]["w_plus"], 1.5)
        self.assertEqual(report["mcnemarFirstAnswer"]["p_value"], 1.0)

    def test_all_equal(self):
        self.assertEqual(wilcoxon_signed_rank([0, 0]), {"n": 0, "w_plus": 0.0,
                                                        "w_minus": 0.0, "p_value": 1.0})

    def test_exact_tail_against_all_sign_assignments(self):
        ranks = [1.5, 1.5, 3, 4.5, 4.5]
        observed = -1.5 + 1.5 + 3 + 4.5 + 4.5
        extreme = sum(abs(sum(s * r for s, r in zip(signs, ranks))) >= observed
                      for signs in product((-1, 1), repeat=len(ranks)))
        for direction in (1, -1):
            stats = wilcoxon_signed_rank([direction * d for d in (-1, 1, 2, 3, 3)])
            self.assertEqual(stats["p_value"], extreme / 2**len(ranks))

    def test_codeupdatearena_upass_from_saved_answers(self):
        path = Path(__file__).parent / "external/codeupdatearena/results_cua.json"
        answers = json.loads(path.read_text())["answers"]
        rows = [dict(r, passed=r["upass"]) for r in answers]
        result = h1_analysis(rows, "Apple", "Qwen3-4B")
        # Of the 2^18 sign assignments, 21,162 are at least as extreme.
        self.assertEqual(result["wilcoxon"], {"n": 18, "w_plus": 45, "w_minus": 126,
                                               "p_value": 21162 / 2**18})
        self.assertEqual(result["mcnemarFirstAnswer"]["p_value"], 0.109375)
        reverse = h1_analysis(rows, "Qwen3-4B", "Apple")
        self.assertEqual(reverse["wilcoxon"]["p_value"], result["wilcoxon"]["p_value"])
