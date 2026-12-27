# Software Requirements Specification
## Functional
- FR1 Login with username and password; roles `admin` and `user`.
- FR2 Upload, list, re-index and delete PDF, DOCX, TXT, CSV (admin, 5 MB limit).
- FR3 Chat returns an answer, sources, similarity scores and the steps taken.
- FR4 Ticket create and read (owner or admin); update and delete (admin).
- FR5 Critical issues, unresolved chats and sensitive requests create tickets.
- FR6 Sensitive requests wait for approval by another administrator.
- FR7 Dashboard, agent logs and audit log (admin).
- FR8 Simulated metrics, anomaly detection and explanation.
- FR9 Jobs: health check, daily summary, incident report, webhook. Health check is scheduled.

## Non functional
- Secrets only from environment variables.
- Works without Gemini (quoted answers).
- Runs on SQLite locally and PostgreSQL in Docker.
- Request logging with duration; `/health` endpoint.
