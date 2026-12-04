"""Document change impact based on explicitly recorded line provenance."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path


def document_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def analyze(before: str, after: str, records: list[dict], source: str) -> dict:
    """Compare texts against 1-based inclusive spans recorded for the old text.

    Insertions are considered to touch both adjacent lines, conservatively.
    Records for other documents are ignored; old-version mismatches are reported.
    """
    old, new = before.splitlines(), after.splitlines()
    changes = []
    for tag, i, j, k, l in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        start, end = (max(1, i), min(len(old), i + 1)) if i == j else (i + 1, j)
        changes.append({"kind": tag, "old_lines": [start, end], "new_lines": [k + 1, l],
                        "before": old[i:j], "after": new[k:l]})
    affected, stale = [], []
    for record in records:
        if record.get("source") != source:
            continue
        if record.get("document_hash") != document_hash(before):
            stale.append(record.get("question", ""))
            continue
        start, end = record["start_line"], record["end_line"]
        if not isinstance(start, int) or not isinstance(end, int) or not (1 <= start <= end <= len(old)):
            raise ValueError(f"Invalid recorded span: {start}..{end}")
        matches = [c for c in changes if c["old_lines"][0] <= end and c["old_lines"][1] >= start]
        if matches:
            affected.append({"id": record.get("id"), "question": record["question"],
                             "answer": record.get("answer"), "metadata": record.get("metadata", {}),
                             "span": [start, end], "changes": matches})
    return {"source": source, "old_hash": document_hash(before), "new_hash": document_hash(after),
            "changes": changes, "affected": affected, "version_mismatches": stale}


def main() -> None:
    parser = argparse.ArgumentParser(description="Find recorded questions touching changed document lines")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("records", type=Path, help="JSON list of retrieval provenance records")
    parser.add_argument("--source", required=True, help="Stable source identifier recorded during retrieval")
    args = parser.parse_args()
    try:
        result = analyze(args.before.read_text(encoding="utf-8"), args.after.read_text(encoding="utf-8"),
                         json.loads(args.records.read_text(encoding="utf-8")), args.source)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
