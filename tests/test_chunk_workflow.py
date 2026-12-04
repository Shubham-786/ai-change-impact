import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from change_impact import ImpactStore
from impact_demo import demo_report
from impact_langchain import record_document

try:
    from langchain_core.documents import Document
except ImportError:
    Document = None


class ChunkTests(unittest.TestCase):
    def test_chunk_maps_to_line_and_retains_identifier(self):
        text = "Heading\nSome refund information.\nOther\n"
        with ImpactStore(":memory:") as store:
            store.record_chunk(source="doc", document=text, question="Refund?", chunk="refund information",
                               chunk_id="chunk-1")
            report = store.compare(source="doc", before=text, after=text.replace("refund", "return"))
            self.assertEqual(report["affected"][0]["span"], [2, 2])
            self.assertEqual(report["affected"][0]["metadata"]["chunk_id"], "chunk-1")

    def test_duplicate_chunk_requires_verified_offset(self):
        text = "same\nsame\n"
        with ImpactStore(":memory:") as store:
            with self.assertRaisesRegex(ValueError, "more than once"):
                store.record_chunk(source="doc", document=text, question="q", chunk="same")
            with self.assertRaisesRegex(ValueError, "exact chunk"):
                store.record_chunk(source="doc", document=text, question="q", chunk="same", start_index=1)
            store.record_chunk(source="doc", document=text, question="q", chunk="same", start_index=5)
            result = store.compare(source="doc", before=text, after="same\nchanged\n")
            self.assertEqual(result["affected"][0]["span"], [2, 2])

    def test_multiline_unicode_and_missing_chunk(self):
        text = "é first\nsecond\nthird"
        with ImpactStore(":memory:") as store:
            store.record_chunk(source="s", document=text, question="q", chunk="first\nsecond")
            result = store.compare(source="s", before=text, after=text.replace("second", "changed"))
            self.assertEqual(result["affected"][0]["span"], [1, 2])
            with self.assertRaisesRegex(ValueError, "not present"):
                store.record_chunk(source="s", document=text, question="q", chunk="missing")

    def test_langchain_adapter_validates_and_excludes_extra_metadata(self):
        doc = SimpleNamespace(page_content="refund", metadata={"start_index": 0, "chunk_id": "c1", "secret": "x"})
        with ImpactStore(":memory:") as store:
            record_document(store, document=doc, source="s", source_text="refund", question="q")
            result = store.compare(source="s", before="refund", after="return")
            self.assertEqual(result["affected"][0]["metadata"], {"chunk_id": "c1"})

    def test_old_database_is_readable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.sqlite3"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE observations (id INTEGER PRIMARY KEY, source TEXT NOT NULL, document_hash TEXT NOT NULL, question TEXT NOT NULL, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL, answer TEXT, metadata TEXT NOT NULL)")
            with ImpactStore(path) as store:
                store.record_chunk(source="s", document="old", question="q", chunk="old")
                self.assertEqual(len(store.compare(source="s", before="old", after="new")["affected"]), 1)

    @unittest.skipIf(Document is None, "optional langchain-core is not installed")
    def test_real_langchain_document(self):
        doc = Document(page_content="Refunds: 30 days", metadata={"start_index": 8, "chunk_id": "p1"})
        text = "Policy\n\nRefunds: 30 days\n"
        with ImpactStore(":memory:") as store:
            record_document(store, document=doc, source="policy", source_text=text, question="Refund?")
            result = store.compare(source="policy", before=text, after=text.replace("30", "14"))
            self.assertEqual(result["affected"][0]["metadata"]["chunk_id"], "p1")

    @unittest.skipIf(Document is None, "optional langchain-core is not installed")
    def test_offline_rag_smoke_project(self):
        from examples.rag_smoke_test import run_check
        report, results = run_check()
        self.assertEqual(len(report["affected"]), 1)
        self.assertTrue(results[0]["changed"])

    def test_demo_uses_real_retrieval(self):
        result = demo_report()
        self.assertEqual(len(result["affected"]), 1)
        self.assertEqual(result["affected"][0]["metadata"]["chunk_id"], "refund-section")


if __name__ == "__main__":
    unittest.main()
