# Business Requirements Document
**Goal:** reduce manual effort in first-line IT support without letting software make sensitive changes alone.

**Users:** employees (ask, raise and track tickets) and IT administrators (triage, approve, monitor).

| ID | Requirement | Priority |
|---|---|---|
| BR1 | Employees get answers from approved documents | Must |
| BR2 | Unresolved problems become tickets with category, priority and team | Must |
| BR3 | Sensitive operations need administrator approval | Must |
| BR4 | Administrators see ticket load and resolution time | Should |
| BR5 | Unusual operational metrics are highlighted | Should |
| BR6 | Routine reports can be run and sent by webhook | Could |

**Out of scope:** real identity, monitoring or ITSM integrations.

**Success measures (targets to test with real users):** share of questions solved without a ticket,
time to first response, share of tickets routed to the right team. None are measured yet.
