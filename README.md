# Enterprise AI Support & Operations Agent (EASOA)

An IT support platform that answers questions from company documents, raises and triages
tickets, and holds sensitive actions until an administrator approves them.
All companies, employees and metrics here are made up.

## Business problem
IT teams spend much of their day reading tickets, searching documents, setting priority and
escalating by hand.

## Business requirements and solution
| Requirement | Solution |
|---|---|
| Quick first answer | RAG over uploaded documents, with sources |
| Consistent triage | Rule based category, priority and team |
| No unsafe automation | Approval record, decided by a different admin |
| Visibility | Dashboard, agent logs, audit trail |

## Architecture
```mermaid
flowchart LR
  U[Streamlit] -->|REST + JWT| API[FastAPI]
  API --> G[LangGraph]
  G --> R[(ChromaDB)]
  G --> L[Gemini or extractive fallback]
  API --> DB[(PostgreSQL / SQLite)]
  API --> M[Anomaly detection]
  API --> A[Jobs and webhook]
```

## Stack
Python 3.12, FastAPI, SQLAlchemy, Alembic, LangGraph, LangChain (Gemini), ChromaDB,
Sentence Transformers, scikit-learn, Streamlit, Plotly, Docker, Pytest.

## Database
`users, tickets, documents, agent_logs, monitoring_events, automation_history, audit_logs, approvals`.
See [architecture](docs/ARCHITECTURE.md).

## RAG pipeline
Extract (PDF, DOCX, TXT, CSV), clean and drop instruction-like lines, chunk (600 characters),
embed, store in ChromaDB, keep hits above `MIN_SIMILARITY`. If nothing passes, the assistant
says it does not know.

## Agent workflow
```mermaid
flowchart TD
  C[Classify] --> K[Retrieve] --> T[Troubleshoot] --> D{Ticket needed?}
  D -- no --> R[Respond]
  D -- yes --> M[Ticket] --> S{Sensitive?}
  S -- yes --> H[Approval] --> R
  S -- no --> R
```

## API
Swagger is at `http://localhost:8000/docs`. Summary in [docs/API.md](docs/API.md).

## Run on Windows (PowerShell)
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-embeddings.txt
copy .env.example .env        # then fill in SECRET_KEY and GOOGLE_API_KEY
$env:ADMIN_PASSWORD="choose-a-password"
$env:USER_PASSWORD="choose-another"
alembic upgrade head
python scripts/seed.py        # first run downloads the embedding model
uvicorn backend.main:app
```
Second terminal (activate the venv again): `streamlit run frontend/app.py`, then open
http://localhost:8501 and log in as `admin` or `asha`.

## Docker
Fill in `.env` (including `POSTGRES_PASSWORD`, `SECRET_KEY`, `ADMIN_PASSWORD`, `USER_PASSWORD`), then
```bash
docker compose up --build -d
docker compose exec backend python scripts/seed.py
```

## Configuration
See `.env.example`. Without `GOOGLE_API_KEY` answers are quoted from the documents.
`EMBEDDING_BACKEND=hashing` needs no model download but matches words, not meaning.
Lower `MIN_SIMILARITY` to about 0.2 with it.

## Testing
`pytest -q` and `python scripts/evaluate.py` (writes [docs/EVALUATION.md](docs/EVALUATION.md)).

## Deployment on free tiers
1. **Database:** create a free PostgreSQL on [Neon](https://neon.tech) and copy the connection string.
2. **Load data from your laptop:** set `DATABASE_URL` to it, then run `alembic upgrade head` and
   `python scripts/seed.py`.
3. **API:** Render web service (free). Build `pip install -r requirements.txt`, start
   `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`. Set `DATABASE_URL`, `SECRET_KEY`,
   `GOOGLE_API_KEY`, `EMBEDDING_BACKEND=hashing`, `MIN_SIMILARITY=0.2`, `PYTHON_VERSION=3.12.3`.
4. **UI:** Streamlit Community Cloud, main file `frontend/app.py`, secret
   `API_URL = "https://your-api.onrender.com"`.

The free API instance has limited memory (too small to rely on for Sentence Transformers),
sleeps when idle and loses local files. The search index is rebuilt from the database at startup.
Free tier terms change, so check them before you deploy.

## Security
Hashed passwords, JWT, roles read from the database, owner checks on tickets, input validation,
login and API rate limits, audit log, upload size and type limits. Document text is treated as
data: the model has no tools and cannot trigger actions.

## Known limitations
- External systems are mocked. Approving a request does not change any real account.
- The injection filter is a simple pattern list and can be bypassed.
- Classification and intent rules are English keywords and will miss other phrasing.
- Rate limiting and the scheduler work for a single server process.
- Each chat message is handled on its own apart from the clarifying follow-up.
- Monitoring data is simulated and regenerated on each refresh.

## Future improvements
LLM or trained classifier compared against the rules, conversation memory, MCP server for the
ticket tools, real identity provider behind the approval step, groundedness scoring.
