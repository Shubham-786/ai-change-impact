"""Offline RAG integration smoke test using LangChain documents and runnables.

Uses keyword retrieval and a deterministic answer function, not an LLM or
vector database. Requires the package and optional langchain-core installed.
"""
import re

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from change_impact import ImpactStore, replay
from impact_langchain import record_document


BEFORE = "Refunds are available within 30 days.\nShipping fees are not refundable.\n"
AFTER = BEFORE.replace("30 days", "14 days")
QUESTION = "How many days are refunds available?"


def make_pipeline(text):
    """Create indexed line documents and a keyword retrieval/answer pipeline."""
    docs = []
    offset = 0
    for index, line in enumerate(text.splitlines(keepends=True)):
        chunk = line.rstrip("\r\n")
        if chunk:
            docs.append(Document(page_content=chunk, metadata={"start_index": offset, "chunk_id": str(index)}))
        offset += len(line)

    def retrieve(question):
        words = set(re.findall(r"\w+", question.lower()))
        return sorted(docs, key=lambda doc: len(words & set(re.findall(r"\w+", doc.page_content.lower()))), reverse=True)[:1]

    def answer(inputs):
        # Deterministic stand-in for generation, so this example is offline.
        return inputs["documents"][0].page_content

    retriever = RunnableLambda(retrieve)
    generator = RunnableLambda(answer)

    def run(question):
        retrieved = retriever.invoke(question)
        return {"documents": retrieved, "answer": generator.invoke({"question": question, "documents": retrieved})}

    return run


def run_check():
    baseline = make_pipeline(BEFORE)(QUESTION)
    with ImpactStore(":memory:") as store:
        for doc in baseline["documents"]:
            record_document(store, document=doc, source="policy", source_text=BEFORE,
                            question=QUESTION, answer=baseline["answer"])
        report = store.compare(source="policy", before=BEFORE, after=AFTER)
        candidate = make_pipeline(AFTER)
        results = replay(report, lambda question: candidate(question)["answer"])
    assert len(report["affected"]) == 1, "changed retrieved chunk was not identified"
    assert results[0]["changed"] is True, "candidate answer change was not detected"
    assert "14 days" in results[0]["candidate_answer"], "candidate used the wrong document version"
    return report, results


if __name__ == "__main__":
    report, results = run_check()
    print(f"Affected observations: {len(report['affected'])}")
    print(f"Baseline: {results[0]['baseline_answer']}")
    print(f"Candidate: {results[0]['candidate_answer']}")
    print("PASS: changed retrieved passage identified and replayed")
