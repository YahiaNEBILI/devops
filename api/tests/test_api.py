from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_info_has_instance_and_version():
    body = client.get("/api/info").json()
    assert {"instance", "version", "uptime_seconds"} <= body.keys()


def test_compute_ok():
    r = client.get("/api/compute?n=10")
    assert r.status_code == 200
    assert r.json()["result"] == 55


def test_compute_rejects_out_of_range():
    assert client.get("/api/compute?n=99").status_code == 400


def test_crash_disabled_by_default():
    assert client.post("/api/crash").status_code == 403


def test_metrics_exposed():
    client.get("/api/health")
    text = client.get("/api/metrics").text
    assert "http_requests_total" in text