# AI Change Impact

Find recorded RAG questions that retrieved a changed passage, then replay those questions against your updated pipeline. AI Change Impact stores provenance locally in SQLite and has no runtime dependencies.

**Status: alpha prototype.** This project is not yet published to PyPI. Its name and API may change. It reports known line-level dependencies, not every potentially affected answer.

## Installation

Requires Python 3.10 or newer. Install a downloaded wheel with:

```bash
python -m pip install ./dist/ai_change_impact_prototype-0.1.0-py3-none-any.whl
```

Or, from a source checkout, use `python -m pip install .`. A public `pip install` by package name will be available only after an owner publishes the distribution to PyPI.

## Record and replay from Python

No external service is required for recording or comparison.

```python
from change_impact import ImpactStore, replay

before = "# Refund policy\nRefunds within 30 days.\n"
after = "# Refund policy\nRefunds within 14 days.\n"

with ImpactStore("impact.sqlite3") as store:
    store.record(source="refund-policy", document=before, question="Refund period?",
                 start_line=2, end_line=2, answer="30 days")
    report = store.compare(source="refund-policy", before=before, after=after)

    # Your callable must use the candidate index or document version.
    results = replay(report, lambda question: "14 days")
    print(results[0]["changed"])  # True
```

`replay` calls the supplied function for each affected observation; it does not update your index, run an evaluator, or verify correctness. Your function can make network calls, incur costs, or have side effects. Repeated observations are replayed separately. Version mismatches appear in the report and require review. The database stores questions, answers, and metadata in plaintext; handle access, retention, and deletion yourself.

## Run

Python 3.10 or newer is required. From this directory:

```bash
python3 -m unittest discover -s tests
python3 impact_prototype.py examples/before.md examples/after.md examples/records.json --source policy
```

The JSON report includes changed lines, affected questions, and records whose document hash does not match the provided old version. To integrate, record the exact source identifier, `document_hash(text)`, question, and 1-based inclusive line range for each retrieved passage. Hash the exact Unicode text passed to `analyze`.

```python
from impact_prototype import analyze, document_hash

before = "Refunds within 30 days.\n"
records = [{"source": "policy", "question": "Refund period?", "start_line": 1,
            "end_line": 1, "document_hash": document_hash(before)}]
report = analyze(before, "Refunds within 14 days.\n", records, source="policy")
```

## Scope and validation

This only identifies recorded retrievals overlapping line-level edits; insertions conservatively touch neighboring lines. It cannot identify indirect dependencies, newly relevant documents, changes in retrieval behavior, or semantic effects. Missing or stale provenance must not be treated as unaffected. Replay requires a user-supplied function; the package does not test answer correctness, parse PDFs, or connect to tracing systems. Run full evaluation suites as well. Source text and questions remain local unless the supplied function sends them elsewhere; reports can contain sensitive content.

Next validate with real users: compare the effort needed to find affected cases in Phoenix, Langfuse, and DeepEval against this approach on the same document changes. Measure setup time, relevant cases found and missed, and developer time saved. No user interviews or competitor hands-on benchmark have yet been conducted.

## Development

Run the test suite with `python -m unittest discover -s tests -v`. Build distributions with `python -m pip install build` followed by `python -m build`. Contributions should include a focused test for behavior changes and avoid collecting user data or sending it over the network without explicit configuration.

## License

MIT. See [LICENSE](LICENSE).
