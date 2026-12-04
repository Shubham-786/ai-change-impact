"""Zero-network demo for the change-impact workflow."""
import argparse
import re
from pathlib import Path

from change_impact import ImpactStore, render_html


def demo_report() -> dict:
    """Index and retrieve small text chunks, then analyze a document change."""
    before = "Refunds are available within 30 days.\nShipping is not refundable.\n"
    after = before.replace("30 days", "14 days")
    question = "How many days are refunds available?"
    words = set(re.findall(r"\w+", question.lower()))
    lines = before.splitlines()
    ranked = sorted(lines, key=lambda line: len(words & set(re.findall(r"\w+", line.lower()))), reverse=True)
    with ImpactStore(":memory:") as store:
        store.record_chunk(source="policy", document=before, question=question,
                           chunk=ranked[0], chunk_id="refund-section", answer="30 days")
        return store.compare(source="policy", before=before, after=after)


def main() -> None:
    parser = argparse.ArgumentParser(description="Explore RAG change impact locally")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Run a zero-network example")
    demo.add_argument("--html", type=Path, help="Write a new HTML report; refuses to overwrite")
    args = parser.parse_args()
    report = demo_report()
    if args.html:
        try:
            with args.html.open("x", encoding="utf-8") as output:
                output.write(render_html(report))
        except OSError as exc:
            parser.error(str(exc))
        print(f"Report saved to {args.html}")
    print(f"Changed blocks: {len(report['changes'])}; affected observations: {len(report['affected'])}")
    for item in report["affected"]:
        print(f"  {item['question']} (chunk: {item['metadata'].get('chunk_id')})")
    print("This only checks recorded passages; run your full evaluation suite too.")


if __name__ == "__main__":
    main()
