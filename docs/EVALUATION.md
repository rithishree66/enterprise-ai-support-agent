# Evaluation results

Run on 2026-12-27 with embedding backend `hashing`, Gemini off.
All data is synthetic and was written alongside the rules, so these numbers are optimistic.
They are not evidence of performance on real tickets.

| Metric | Result |
|---|---|
| Retrieval hit@1 | 6/8 |
| Retrieval hit@3 | 6/8 |
| Off-topic questions correctly given no passage | 1/2 |
| Category classification | 19/20 |
| Priority classification | 18/20 |
| Workflow runs completed without error | 20/20 |
| Anomaly precision (5 simulated seeds) | 1.00 |
| Anomaly recall (5 simulated seeds) | 1.00 |
| `/health` median response, in-process | 2.3 ms |

Answer groundedness is **not measured**. Offline mode quotes the passage directly, and
Gemini answers need manual review against the cited passages.
The injected anomalies are large spikes, which are much easier to catch than gradual drift.
