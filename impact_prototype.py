"""Document change impact based on explicitly recorded line provenance."""
import argparse
import difflib
import hashlib
import html
import json
from pathlib import Path


def document_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def render_flow(report: dict) -> str:
    """Render a Mermaid diagram of a completed change-impact analysis.

    The diagram contains counts, not question text or source contents. Mermaid
    rendering requires a compatible viewer such as GitHub Markdown.
    """
    changes = len(report["changes"])
    affected = len(report["affected"])
    stale = len(report["version_mismatches"])
    return "\n".join([
        "flowchart LR",
        '    A["Before and after documents"] --> B["Line diff"]',
        f'    B --> C["{changes} change blocks"]',
        '    D["Recorded retrievals"] --> E["Version and span matching"]',
        '    C --> E',
        f'    E --> F["{affected} affected observations"]',
        f'    E --> G["{stale} version mismatches"]',
        '    F -.-> H["Optional caller-provided replay"]',
    ])


def render_html(report: dict) -> str:
    """Create a self-contained HTML report containing potentially sensitive data."""
    escape = lambda value: html.escape(str(value), quote=True)
    changes = report["changes"]
    affected = report["affected"]
    stale = report["version_mismatches"]
    change_rows = "".join(
        f'<li><strong>{escape(c["kind"])}</strong> · old lines {escape(c["old_lines"])}'
        f'<pre>- {escape(chr(10).join(c["before"]))}\n+ {escape(chr(10).join(c["after"]))}</pre></li>'
        for c in changes) or "<li>No changed lines found.</li>"
    def question_row(item: dict) -> str:
        evidence = "".join(f'<li>Overlaps {escape(c["kind"])} at old lines {escape(c["old_lines"])}</li>'
                           for c in item["changes"])
        return (f'<li>{escape(item["question"])} <small>· lines {escape(item["span"])}</small>'
                f'<ul>{evidence}</ul></li>')

    questions = "".join(question_row(item) for item in affected) or "<li>No recorded spans matched.</li>"
    mismatches = "".join(f"<li>{escape(question)}</li>" for question in stale) or "<li>None.</li>"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Change impact report</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1000px;margin:2rem auto;padding:0 1rem;color:#172033}}
.flow{{display:flex;flex-wrap:wrap;gap:.7rem;margin:1.5rem 0}} .flow a{{border:1px solid #cad5e4;border-radius:.5rem;padding:.8rem;color:#174b91;text-decoration:none;background:#f4f8ff}}
details{{border:1px solid #dce3ed;border-radius:.5rem;padding:1rem;margin:.8rem 0}} summary{{cursor:pointer;font-weight:600}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f6f8;padding:.8rem;border-radius:.4rem}} small{{color:#56657b}}
</style></head><body><h1>Change impact report</h1><p>Source: {escape(report["source"])}</p>
<nav class="flow" aria-label="Analysis steps"><a href="#changes">1. Changes · {len(changes)}</a><a href="#affected">2. Affected · {len(affected)}</a><a href="#stale">3. Version mismatches · {len(stale)}</a></nav>
<p>Recorded observations: {escape(report.get("observation_count", "unknown"))}; matching document version: {escape(report.get("matched_version_count", "unknown"))}.</p>
<p>This report only covers recorded spans. No matches do not prove that other answers are unaffected.</p>
<details id="changes" open><summary>Changed lines</summary><ul>{change_rows}</ul></details>
<details id="affected" open><summary>Affected observations</summary><ul>{questions}</ul></details>
<details id="stale" open><summary>Version mismatches</summary><p>These records refer to another document version and need review.</p><ul>{mismatches}</ul></details>
<p><small>Replay is optional and is not performed when creating this report. This file contains source excerpts and questions; protect it accordingly.</small></p></body></html>'''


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
    old_hash = document_hash(before)
    observations = 0
    for record in records:
        if record.get("source") != source:
            continue
        observations += 1
        if record.get("document_hash") != old_hash:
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
    return {"source": source, "old_hash": old_hash, "new_hash": document_hash(after),
            "changes": changes, "affected": affected, "version_mismatches": stale,
            "observation_count": observations, "matched_version_count": observations - len(stale)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Find recorded questions touching changed document lines")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("records", type=Path, help="JSON list of retrieval provenance records")
    parser.add_argument("--source", required=True, help="Stable source identifier recorded during retrieval")
    parser.add_argument("--format", choices=("json", "mermaid", "html"), default="json",
                        help="Output format (default: json)")
    args = parser.parse_args()
    try:
        with args.before.open(encoding="utf-8", newline="") as file:
            before = file.read()
        with args.after.open(encoding="utf-8", newline="") as file:
            after = file.read()
        result = analyze(before, after,
                         json.loads(args.records.read_text(encoding="utf-8")), args.source)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.error(str(exc))
    if args.format == "mermaid":
        print(render_flow(result))
    elif args.format == "html":
        print(render_html(result))
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
