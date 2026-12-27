def make(client, headers, text="My laptop battery drains very fast"):
    return client.post("/api/tickets", json={"description": text}, headers=headers).json()


def test_crud(client, login):
    user, admin = login("asha"), login("admin")
    ticket = make(client, user)
    assert ticket["category"] == "Hardware issues" and ticket["assigned_team"] == "Desktop Support"
    url = f"/api/tickets/{ticket['id']}"
    assert client.get(url, headers=user).status_code == 200
    done = client.patch(url, json={"status": "Resolved"}, headers=admin).json()
    assert done["resolved_at"]
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url, headers=admin).status_code == 404


def test_users_cannot_see_others_tickets(client, login):
    ticket = make(client, login("asha"))
    other = login("ravi")
    assert client.get(f"/api/tickets/{ticket['id']}", headers=other).status_code == 404
    assert client.get("/api/tickets", headers=other).json() == []


def test_recurring_flag(client, login):
    user = login("asha")
    results = [make(client, user, "The VPN is not connecting again") for _ in range(4)]
    assert [t["recurring"] for t in results] == [False, False, False, True]
