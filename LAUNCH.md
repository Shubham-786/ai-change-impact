# Launch and validation plan

The target of 15–20k users in 10–15 days is an aspiration, not a forecast. No user research, conversion data, or user count has been established. Do not claim measured recall, production readiness, or adoption without evidence.

## Before public launch

- Test the candidate with a real RAG application and a production retrieval pipeline; the included LangChain smoke test uses keyword retrieval and deterministic generation rather than an LLM or vector database.
- Recruit developers for interviews through channels where outreach is welcome. Do not send messages or create posts without authorization.
- Prepare an anonymized evaluation set with changed and unchanged passages, duplicates, stale versions, and missing provenance. Report missed cases and false alarms, not only successful examples.
- Validate clean installation, supported Python versions, schema compatibility, and privacy behavior. Keep the alpha warning until warranted otherwise.
- Set up PyPI/TestPyPI trusted publishing as described in RELEASING.md. Never publish real customer data or secrets in examples.

## Distribution experiments

Publish a short demo and a transparent README, then share them with relevant Python/RAG communities according to their rules. Seek feedback from maintainers and practitioners; avoid unsolicited bulk messages. Track visits, unique installers where measurable, demo completion, repeat use, issues, and evidence of solved problems. Downloads are not equivalent to unique users.

Review results after each channel and focus on the ones that lead to repeat usage. Choose release priorities from actual user failures, not a feature-count target.
