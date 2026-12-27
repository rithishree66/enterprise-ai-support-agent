from backend.services.classifier import sensitive_action


def chat(client, headers, message, **extra):
    return client.post("/api/chat", json={"message": message, **extra}, headers=headers).json()


def test_question_does_not_create_ticket(client, login):
    res = chat(client, login("asha"), "How do I reset my password?")
    assert res["ticket_id"] is None and res["approval_id"] is None


def test_outage_creates_ticket(client, login):
    res = chat(client, login("asha"), "The payroll portal is down for everyone")
    assert res["ticket_id"] and res["priority"] == "Critical"


def test_unresolved_creates_ticket(client, login):
    res = chat(client, login("asha"), "My VPN is not connecting", create_ticket=True)
    assert res["ticket_id"]


def test_vague_request_asks_for_details(client, login):
    assert chat(client, login("asha"), "it broke")["needs_info"]


def test_sensitive_action_needs_approval(client, login):
    user, admin = login("asha"), login("admin")
    res = chat(client, user, "Please reset the password for my account")
    assert res["approval_id"]
    url = f"/api/approvals/{res['approval_id']}"
    assert client.post(url, json={"approve": True}, headers=user).status_code == 403
    ticket = f"/api/tickets/{res['ticket_id']}"
    assert client.patch(ticket, json={"status": "Resolved"}, headers=admin).status_code == 409
    done = client.post(url, json={"approve": True}, headers=admin).json()
    assert done["result"] == {"executed": True, "mock": True, "action": "reset_password"}
    assert client.post(url, json={"approve": True}, headers=admin).status_code == 409


def test_rejected_request_is_not_executed(client, login):
    res = chat(client, login("asha"), "Disable the account of employee EMP009")
    done = client.post(f"/api/approvals/{res['approval_id']}", json={"approve": False},
                       headers=login("admin")).json()
    assert done["result"] == {"executed": False}


def test_admin_cannot_approve_own_request(client, login):
    admin = login("admin")
    res = chat(client, admin, "Restart the database server now")
    out = client.post(f"/api/approvals/{res['approval_id']}", json={"approve": True}, headers=admin)
    assert out.status_code == 403


def test_how_to_is_not_an_action():
    assert sensitive_action("How do I unlock my account?") is None
    assert sensitive_action("Please unlock my account") == "unlock_account"


def test_agent_steps_are_logged(client, login):
    chat(client, login("asha"), "My laptop screen is flickering")
    logs = client.get("/api/logs/agents", headers=login("admin")).json()
    assert [s["agent"] for s in logs[0]["steps"]][0] == "Intent classification"
