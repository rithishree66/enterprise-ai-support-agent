# Automated test cases

Run with `pytest -q`.

| File | Case |
|---|---|
| test_agents.py | question does not create ticket |
| test_agents.py | outage creates ticket |
| test_agents.py | unresolved creates ticket |
| test_agents.py | vague request asks for details |
| test_agents.py | sensitive action needs approval |
| test_agents.py | rejected request is not executed |
| test_agents.py | admin cannot approve own request |
| test_agents.py | how to is not an action |
| test_agents.py | agent steps are logged |
| test_api.py | health |
| test_api.py | login required |
| test_api.py | wrong password |
| test_api.py | normal user cannot use admin routes |
| test_api.py | admin dashboard and monitoring |
| test_api.py | automation jobs |
| test_api.py | input validation |
| test_api.py | rate limit |
| test_rag.py | upload search reindex delete |
| test_rag.py | off topic returns nothing |
| test_rag.py | duplicate and bad type rejected |
| test_rag.py | only admin uploads |
| test_rag.py | injection lines removed |
| test_rag.py | docx and csv |
| test_rag.py | long text is chunked |
| test_rag.py | empty file |
| test_tickets.py | crud |
| test_tickets.py | users cannot see others tickets |
| test_tickets.py | recurring flag |
