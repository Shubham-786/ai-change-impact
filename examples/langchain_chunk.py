"""Record a LangChain Document retrieved from local source text.

Run with: python -m pip install langchain-core && python examples/langchain_chunk.py
"""
from langchain_core.documents import Document

from change_impact import ImpactStore, render_html
from impact_langchain import record_document


def main() -> None:
    before = "Refund policy\nRefunds are available for 30 days.\nShipping is separate.\n"
    after = before.replace("30 days", "14 days")
    paragraph = "Refunds are available for 30 days."

    # In a real app this Document comes from a retriever; its start_index must
    # refer to the exact original source text, not a transformed copy.
    retrieved = Document(page_content=paragraph,
                         metadata={"start_index": before.index(paragraph), "chunk_id": "refund-1"})
    with ImpactStore(":memory:") as store:
        record_document(store, document=retrieved, source="policy", source_text=before,
                        question="What is the refund period?")
        report = store.compare(source="policy", before=before, after=after)
        print(f"Affected questions: {len(report['affected'])}")
        print(f"HTML report size: {len(render_html(report))} characters")


if __name__ == "__main__":
    main()
