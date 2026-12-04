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

    def record_chunk(self, *, source: str, document: str, question: str, chunk: str,
                     start_index: int | None = None, chunk_id: str | None = None,
                     answer: str | None = None, metadata: dict[str, Any] | None = None) -> int:
        """Record an exact retrieved chunk, using a Python character offset if needed.

        Without an offset, a chunk must occur exactly once. Offsets count Unicode
        characters, not UTF-8 bytes. Ambiguous or transformed chunks are rejected.
        """
        if not isinstance(chunk, str) or not chunk:
            raise ValueError("chunk must be a nonempty string")
        if start_index is None:
            start_index = document.find(chunk)
            if start_index < 0:
                raise ValueError("chunk is not present in document")
            if document.find(chunk, start_index + 1) != -1:
                raise ValueError("chunk occurs more than once; provide start_index")
        if type(start_index) is not int or start_index < 0 or document[start_index:start_index + len(chunk)] != chunk:
            raise ValueError("start_index does not identify the exact chunk in document")
        start_line = len(document[:start_index].splitlines()) + 1
        # A preceding non-terminated line is the line containing the chunk.
        if start_index and not document[:start_index].endswith(("\n", "\r", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")):
            start_line -= 1
        end_offset = start_index + len(chunk) - 1
        end_line = len(document[:end_offset].splitlines()) + 1
        if end_offset and not document[:end_offset].endswith(("\n", "\r", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")):
            end_line -= 1
        extra = dict(metadata or {})
        if chunk_id is not None:
            extra["chunk_id"] = chunk_id
        return self.record(source=source, document=document, question=question, start_line=start_line,
                           end_line=end_line, answer=answer, metadata=extra)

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
