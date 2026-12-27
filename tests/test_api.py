def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_login_required(client):
    assert client.get("/api/tickets").status_code == 401


def test_wrong_password(client):
    res = client.post("/api/auth/login", json={"username": "asha", "password": "wrong-password"})
    assert res.status_code == 401


def test_normal_user_cannot_use_admin_routes(client, login):
    headers = login("asha")
    for url in ("/api/dashboard", "/api/approvals", "/api/logs/audit"):
        assert client.get(url, headers=headers).status_code == 403


def test_admin_dashboard_and_monitoring(client, login):
    headers = login("admin")
    assert client.post("/api/monitoring/refresh", headers=headers).json()["anomalies"] > 0
    assert client.get("/api/dashboard", headers=headers).json()["anomalies"] > 0
    events = client.get("/api/monitoring", headers=headers).json()
    bad = next(e for e in events if e["is_anomaly"])
    text = client.get(f"/api/monitoring/{bad['id']}/explain", headers=headers).json()["explanation"]
    assert "Simulated" in text


def test_automation_jobs(client, login):
    headers = login("admin")
    for job in ("health_check", "daily_summary", "incident_report", "notify_summary"):
        assert client.post(f"/api/automation/{job}", headers=headers).json()["status"] == "success"
    assert client.post("/api/automation/rm_rf", headers=headers).status_code == 404


def test_input_validation(client, login):
    res = client.post("/api/chat", json={"message": ""}, headers=login("asha"))
    assert res.status_code == 422


def test_rate_limit(client, monkeypatch):
    from backend.config import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 2)
    body = {"username": "asha", "password": "wrong-password"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(3)]
    assert codes[-1] == 429
