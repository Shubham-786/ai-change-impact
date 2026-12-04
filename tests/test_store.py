import tempfile
import unittest
from pathlib import Path

from change_impact import ImpactStore, replay


class StoreTests(unittest.TestCase):
    def test_persistence_comparison_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.sqlite3"
            before = "heading\n30 days\nshipping\n"
            with ImpactStore(path) as store:
                obs = store.record(source="policy", document=before, question="Refund?", start_line=2,
                                   end_line=2, answer="30 days", metadata={"case": 1})
                store.record(source="other", document=before, question="Other?", start_line=2, end_line=2)
            with ImpactStore(path) as store:
                report = store.compare(source="policy", before=before, after=before.replace("30", "14"))
                self.assertEqual(report["affected"][0]["id"], obs)
                self.assertEqual(report["affected"][0]["metadata"], {"case": 1})
                result = replay(report, lambda question: "14 days")
                self.assertEqual(result[0]["baseline_answer"], "30 days")
                self.assertTrue(result[0]["changed"])

    def test_stale_and_invalid_range(self):
        with ImpactStore(":memory:") as store:
            with self.assertRaises(ValueError):
                store.record(source="s", document="a", question="q", start_line=0, end_line=1)
            store.record(source="s", document="a", question="q", start_line=1, end_line=1)
            report = store.compare(source="s", before="b", after="c")
            self.assertEqual(report["version_mismatches"], ["q"])
            self.assertEqual(replay(report, lambda _: "unused"), [])

    def test_replay_rejects_non_string(self):
        with self.assertRaises(TypeError):
            replay({"affected": [{"question": "q"}]}, lambda _: None)


if __name__ == "__main__":
    unittest.main()
