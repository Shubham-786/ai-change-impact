import unittest
from impact_prototype import analyze, document_hash


class ImpactTests(unittest.TestCase):
    def setUp(self):
        self.old = "Intro\nRefunds within 30 days.\nShipping details.\n"
        self.record = {"source": "policy", "question": "Refund period?", "start_line": 2,
                       "end_line": 2, "document_hash": document_hash(self.old)}

    def test_change_and_unrelated_source(self):
        result = analyze(self.old, self.old.replace("30 days", "14 days"),
                         [self.record, dict(self.record, source="other")], "policy")
        self.assertEqual([x["question"] for x in result["affected"]], ["Refund period?"])

    def test_unchanged_and_stale(self):
        result = analyze(self.old, self.old, [dict(self.record, document_hash="old")], "policy")
        self.assertEqual(result["affected"], [])
        self.assertEqual(result["version_mismatches"], ["Refund period?"])

    def test_insertion_considers_adjacent_lines(self):
        result = analyze(self.old, self.old.replace("Shipping", "New policy.\nShipping"), [self.record], "policy")
        self.assertEqual(len(result["affected"]), 1)

    def test_invalid_span_rejected(self):
        with self.assertRaises(ValueError):
            analyze(self.old, self.old, [dict(self.record, start_line=0)], "policy")


if __name__ == "__main__":
    unittest.main()
