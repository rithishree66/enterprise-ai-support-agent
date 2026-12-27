# System architecture
| Part | Folder | Job |
|---|---|---|
| UI | `frontend/` | Calls the API only |
| API | `backend/api` | Authentication, roles, validation |
| Agents | `backend/agents` | LangGraph state and routing |
| RAG | `backend/rag` | Documents and search |
| Services | `backend/services` | Triage rules, tickets, Gemini |
| Monitoring | `backend/monitoring` | Simulated metrics and detection |
| Automation | `backend/automation` | Jobs and webhook |

## Data model
```mermaid
erDiagram
  users ||--o{ tickets : raises
  users ||--o{ documents : uploads
  users ||--o{ agent_logs : runs
  users |o--o{ audit_logs : performs
  users |o--o{ automation_history : triggers
  users ||--o{ approvals : "requests and decides"
  tickets ||--o{ approvals : needs
  tickets |o--o{ agent_logs : "created in"
```
`monitoring_events` stands alone.

## Design decisions
- **Rules for triage and sensitive actions.** Same input gives the same result, and a document cannot
  talk the system into an action. The cost is weaker handling of unusual wording.
- **Approvals stored in the database** and not as a paused graph, so they survive restarts and can be audited.
- **Gemini only writes the answer.** It has no tools.
- **Anomaly detection** combines Isolation Forest with a robust z-score to cut false alarms.
