import unittest
from unittest.mock import patch
from impact_prototype import analyze, document_hash, render_flow, render_html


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

    def test_document_hash_is_not_recomputed_for_each_record(self):
        from impact_prototype import document_hash as actual_hash
        with patch("impact_prototype.document_hash", wraps=actual_hash) as hashed:
            analyze(self.old, self.old, [self.record] * 100, "policy")
        self.assertEqual(hashed.call_count, 2)

    def test_insertion_considers_adjacent_lines(self):
        result = analyze(self.old, self.old.replace("Shipping", "New policy.\nShipping"), [self.record], "policy")
        self.assertEqual(len(result["affected"]), 1)

    def test_invalid_span_rejected(self):
        with self.assertRaises(ValueError):
            analyze(self.old, self.old, [dict(self.record, start_line=0)], "policy")

    def test_flow_includes_counts_without_source_text(self):
        report = analyze(self.old, self.old.replace("30 days", "14 days"),
                         [self.record, dict(self.record, question="stale", document_hash="old")], "policy")
        diagram = render_flow(report)
        self.assertIn('1 affected observations', diagram)
        self.assertIn('1 version mismatches', diagram)
        self.assertNotIn('Refund period?', diagram)
        self.assertNotIn('30 days', diagram)

    def test_html_escapes_user_content(self):
        report = analyze(self.old, self.old.replace("30 days", "<script>alert(1)</script>"),
                         [dict(self.record, question="<img src=x onerror=alert(1)>")], "policy")
        page = render_html(report)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&lt;img", page)
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img", page)


if __name__ == "__main__":
    unittest.main()
