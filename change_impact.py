"""Local provenance storage and targeted replay for RAG applications.

Line numbers refer to the exact source text, using 1-based inclusive ranges.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Callable

from impact_prototype import analyze, document_hash, render_flow, render_html


class ImpactStore:
    """A SQLite-backed collection of retrieval observations.

    Use one instance per thread. The database contains questions and optional
    answers, so callers should store it with appropriate access controls.
    """

    def __init__(self, path: str | Path = "impact.sqlite3") -> None:
        self._db = sqlite3.connect(str(path))
        self._db.execute("""CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY, source TEXT NOT NULL, document_hash TEXT NOT NULL,
            question TEXT NOT NULL, start_line INTEGER NOT NULL, end_line INTEGER NOT NULL,
            answer TEXT, metadata TEXT NOT NULL
        )""")
        self._db.execute("CREATE INDEX IF NOT EXISTS observations_source ON observations(source)")
        self._db.commit()

    def __enter__(self) -> ImpactStore:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        self._db.close()

    def record(self, *, source: str, document: str, question: str, start_line: int,
               end_line: int, answer: str | None = None,
               metadata: dict[str, Any] | None = None) -> int:
        """Store one retrieved passage and return its observation ID."""
        if not source or not question:
            raise ValueError("source and question must be nonempty")
        if type(start_line) is not int or type(end_line) is not int or not 1 <= start_line <= end_line <= len(document.splitlines()):
            raise ValueError("line range must be within the document")
        encoded = json.dumps(metadata if metadata is not None else {}, allow_nan=False)
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO observations(source, document_hash, question, start_line, end_line, answer, metadata) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (source, document_hash(document), question, start_line, end_line, answer, encoded))
        return int(cursor.lastrowid)

    def compare(self, *, source: str, before: str, after: str) -> dict[str, Any]:
        """Return known affected observations and version mismatches."""
        rows = self._db.execute(
            "SELECT id, source, document_hash, question, start_line, end_line, answer, metadata FROM observations WHERE source = ? ORDER BY id",
            (source,)).fetchall()
        records = [dict(zip(("id", "source", "document_hash", "question", "start_line", "end_line", "answer", "metadata"), row)) for row in rows]
        for record in records:
            record["metadata"] = json.loads(record["metadata"])
        return analyze(before, after, records, source)


def replay(report: dict[str, Any], pipeline: Callable[[str], str]) -> list[dict[str, Any]]:
    """Call the supplied pipeline once per affected observation.

    This executes application code and may incur costs or side effects. It does
    not change or configure the pipeline's data source. Exceptions propagate.
    """
    results = []
    for item in report["affected"]:
        candidate = pipeline(item["question"])
        if not isinstance(candidate, str):
            raise TypeError("pipeline must return a string")
        results.append({"observation_id": item.get("id"), "question": item["question"],
                        "baseline_answer": item.get("answer"), "candidate_answer": candidate,
                        "changed": None if item.get("answer") is None else item["answer"] != candidate})
    return results
