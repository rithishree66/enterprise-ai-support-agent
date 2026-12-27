# 10 minute demo
Seed first. Use two browser windows: `asha` (employee) and `admin`.

| Time | Show | Say |
|---|---|---|
| 0:00 | README diagram | The problem, and that the model cannot run actions |
| 1:00 | asha: "My company VPN is not connecting. How can I troubleshoot it?" | Retrieval, source and score |
| 2:30 | Click "Not resolved, create a ticket" | Category, priority, team |
| 3:30 | asha: "What is the cafeteria menu today?" | It should refuse to guess (check this beforehand) |
| 4:00 | asha: "Please unlock my account" | Ticket is pending approval |
| 5:00 | admin: Approvals, approve | Mock execution, self-approval blocked |
| 6:00 | admin: Logs | Each agent step and the audit trail |
| 7:00 | admin: Dashboard, Monitoring | Simulated data, explain one anomaly |
| 8:30 | `pytest -q`, EVALUATION.md | What was measured and what was not |
| 9:30 | Known limitations | What you would build next |

## Likely questions
- **Why rules and not the LLM for triage?** Predictable, testable and free. I would compare both on real labelled tickets.
- **How do you handle prompt injection?** Lines are filtered, passages are marked untrusted, and the model has no tools. The filter alone is not enough.
- **What breaks at scale?** In-memory rate limiter, in-process scheduler, local ChromaDB.
