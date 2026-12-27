# API
All `/api` routes except login need `Authorization: Bearer <token>`. Full schemas are at `/docs`.

| Method | Path |
|---|---|
| POST | `/api/auth/login` |
| POST | `/api/chat` |
| POST | `/api/tickets` |
| GET | `/api/tickets` |
| GET | `/api/tickets/{ticket_id}` |
| PATCH | `/api/tickets/{ticket_id}` |
| DELETE | `/api/tickets/{ticket_id}` |
| GET | `/api/approvals` |
| POST | `/api/approvals/{approval_id}` |
| GET | `/api/documents` |
| POST | `/api/documents` |
| POST | `/api/documents/{doc_id}/reindex` |
| DELETE | `/api/documents/{doc_id}` |
| POST | `/api/monitoring/refresh` |
| GET | `/api/monitoring` |
| GET | `/api/monitoring/{event_id}/explain` |
| POST | `/api/automation/{name}` |
| GET | `/api/dashboard` |
| GET | `/api/logs/agents` |
| GET | `/api/logs/audit` |
| GET | `/health` |

Errors are returned as `{"detail": "..."}` with status 400, 401, 403, 404, 409, 413, 422, 429 or 500.
