import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from change_impact import ImpactStore


class CompareCLITests(unittest.TestCase):
    def test_compare_real_database_and_preserve_crlf(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = "Header\r\nRefunds: 30 days\r\n"
            after = before.replace("30", "14")
            (root / "before.txt").write_bytes(before.encode())
            (root / "after.txt").write_bytes(after.encode())
            with ImpactStore(root / "observations.db") as store:
                store.record(source="policy", document=before, question="Refund?", start_line=2, end_line=2)
            result = subprocess.run([sys.executable, "-m", "impact_demo", "compare", "--db", str(root / "observations.db"),
                                     "--source", "policy", "--before", str(root / "before.txt"), "--after", str(root / "after.txt"),
                                     "--fail-on-impact"], text=True, capture_output=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["observation_count"], 1)
            self.assertEqual(report["matched_version_count"], 1)
            self.assertEqual(len(report["affected"]), 1)
            (root / "after.txt").write_bytes(before.encode())
            unchanged = subprocess.run(result.args, text=True, capture_output=True)
            self.assertEqual(unchanged.returncode, 0, unchanged.stderr)
            (root / "before.txt").write_text("different version", encoding="utf-8")
            stale = subprocess.run(result.args, text=True, capture_output=True)
            self.assertEqual(stale.returncode, 1, stale.stderr)
            self.assertEqual(json.loads(stale.stdout)["version_mismatches"], ["Refund?"])

    def test_unknown_source_fails_gate_and_missing_db_is_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            before = root / "before.txt"
            before.write_text("text", encoding="utf-8")
            database = root / "observations.db"
            with ImpactStore(database):
                pass
            arguments = [sys.executable, "-m", "impact_demo", "compare", "--db", str(database), "--source", "unknown",
                         "--before", str(before), "--after", str(before), "--fail-on-impact"]
            result = subprocess.run(arguments, text=True, capture_output=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["observation_count"], 0)
            arguments[arguments.index(str(database))] = str(root / "missing.db")
            result = subprocess.run(arguments, text=True, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertFalse((root / "missing.db").exists())


if __name__ == "__main__":
    unittest.main()
