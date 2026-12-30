import os, tempfile
os.environ.setdefault("OVERBILL_DB", os.path.join(tempfile.mkdtemp(prefix="ob-api-"), "test.db"))

from fastapi.testclient import TestClient

from overbill.api import app

client = TestClient(app)


def test_seed_and_overview():
    seed = client.post("/api/seed").json()
    assert seed["leases"] == 10
    data = client.get("/api/overview").json()
    assert data["totals"]["audits"] == 20
    assert data["totals"]["overcharge"] > 0
    assert data["by_type"]


def test_audit_detail_and_letter_flow():
    audits = client.get("/api/audits").json()["audits"]
    top = audits[0]
    detail = client.get(f"/api/audits/{top['id']}").json()
    assert detail["findings"]
    created = client.post(f"/api/audits/{top['id']}/letter").json()
    assert created["id"]
    text = client.get(f"/api/letters/{created['id']}")
    assert text.status_code == 200 and "CAM reconciliation" in text.text
    marked = client.post(f"/api/letters/{created['id']}/mark", json={"action": "recovered"}).json()
    assert marked["action"] == "recovered"
    assert client.get(f"/api/audits/{top['id']}").json()["status"] == "recovered"


def test_properties_listing():
    props = client.get("/api/properties").json()["properties"]
    assert len(props) == 2
    assert all(p["leases"] for p in props)
