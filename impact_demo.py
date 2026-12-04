"""Zero-network demo for the change-impact workflow."""
import argparse
import json
import re
import sqlite3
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
    compare = commands.add_parser("compare", help="Compare source versions against a recorded SQLite database")
    compare.add_argument("--db", type=Path, required=True, help="Existing observations database")
    compare.add_argument("--source", required=True)
    compare.add_argument("--before", type=Path, required=True)
    compare.add_argument("--after", type=Path, required=True)
    compare.add_argument("--format", choices=("json", "html"), default="json")
    compare.add_argument("--fail-on-impact", action="store_true", help="Exit 1 if affected, stale, or no matching observations")
    args = parser.parse_args()
    if args.command == "compare":
        if not args.db.is_file():
            parser.error("database does not exist or is not a regular file")
        try:
            with args.before.open(encoding="utf-8", newline="") as file:
                before = file.read()
            with args.after.open(encoding="utf-8", newline="") as file:
                after = file.read()
            # Open an existing database read-only to avoid creating or modifying it.
            with sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True) as db:
                rows = db.execute("SELECT id, source, document_hash, question, start_line, end_line, answer, metadata FROM observations WHERE source = ? ORDER BY id", (args.source,)).fetchall()
            names = ("id", "source", "document_hash", "question", "start_line", "end_line", "answer", "metadata")
            records = [dict(zip(names, row)) for row in rows]
            for record in records:
                record["metadata"] = json.loads(record["metadata"])
            from impact_prototype import analyze
            report = analyze(before, after, records, args.source)
        except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
            parser.error(str(exc))
        print(render_html(report) if args.format == "html" else json.dumps(report, indent=2, ensure_ascii=False))
        if args.fail_on_impact and (report["affected"] or report["version_mismatches"] or not report["observation_count"]):
            raise SystemExit(1)
        return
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
