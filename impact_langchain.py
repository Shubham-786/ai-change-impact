"""Optional adapter for LangChain-style Document objects, without imports."""
from typing import Any

from change_impact import ImpactStore


def record_document(store: ImpactStore, *, document: Any, source: str,
                    source_text: str, question: str, answer: str | None = None) -> int:
    """Record a retrieved Document with exact source text and optional start_index.

    Document.page_content must match source_text exactly. A metadata start_index
    is interpreted as a Python character offset. Metadata is not copied, so
    callers control what they persist.
    """
    metadata = document.metadata
    return store.record_chunk(source=source, document=source_text, question=question,
                              chunk=document.page_content, start_index=metadata.get("start_index"),
                              chunk_id=str(metadata["chunk_id"]) if "chunk_id" in metadata else None,
                              answer=answer)
