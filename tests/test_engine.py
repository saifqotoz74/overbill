import pytest

from overbill import engine
from overbill.db import connect, init
from overbill.letters import build_letter
from overbill.seed import seed


@pytest.fixture()
def conn():
    c = connect(); init(c)
    seed(c)
    engine.run_all(c)
    yield c
    c.close()


def test_excluded_capital_is_removed():
    items = [{"category": "taxes", "amount": 1000}, {"category": "capital", "amount": 500},
             {"category": "marketing", "amount": 200}]
    total, adjustments = engine.allowable_expenses(items, ["capital"], None)
    assert total == pytest.approx(1200.0)
    types = {a["type"] for a in adjustments}
    assert "excluded_category" in types


def test_management_fee_is_recomputed_against_allowable_cam():
    items = [{"category": "taxes", "amount": 1000}, {"category": "management", "amount": 90}]
    total, adjustments = engine.allowable_expenses(items, [], 4)
    assert total == pytest.approx(1040.0)  # 1000 + 4% fee, not the 90 billed
    assert adjustments[0]["type"] == "management_fee"
    assert adjustments[0]["amount"] == pytest.approx(50.0)


def test_pro_rata_share_is_recomputed_from_square_footage(conn):
    row = conn.execute(
        """SELECT a.id FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           WHERE l.tenant='Northgate Dental' LIMIT 1""").fetchone()
    detail = engine.audit_billing(conn, conn.execute("SELECT billing_id FROM audits WHERE id=?", (row["id"],)).fetchone()["billing_id"])
    assert detail["share_billed"] > detail["share_expected"] + 0.0005
    assert any(f["type"] == "pro_rata" for f in detail["findings"])


def test_cap_limits_the_increase(conn):
    rows = conn.execute(
        """SELECT a.id FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           WHERE l.cap_pct IS NOT NULL AND l.cap_type='cumulative' AND a.year=2026""").fetchall()
    assert rows
    found = False
    for r in rows:
        detail = engine.audit_billing(conn, conn.execute("SELECT billing_id FROM audits WHERE id=?", (r["id"],)).fetchone()["billing_id"])
        found = found or any(f["type"] == "cap" for f in detail["findings"])
    assert found


def test_overcharge_is_positive_for_the_padded_tenants(conn):
    data = engine.summary(conn)
    assert data["totals"]["overcharge"] > 0
    assert data["totals"]["tenants_overcharged"] >= 3
    top = data["audits"][0]
    assert top["overcharge"] > 1000


def test_letter_sums_positive_findings(conn):
    audit_id = conn.execute("SELECT id FROM audits ORDER BY overcharge DESC LIMIT 1").fetchone()["id"]
    letter = build_letter(conn, audit_id)
    assert "request a credit" in letter["body"]
    assert letter["total"] > 0
    assert "$" in letter["body"]


def test_correctly_billed_tenant_still_catches_property_level_issues(conn):
    # Tessellate Labs is billed at the right share, so its findings come from the
    # statement itself (capital, marketing, management fee), not from the share.
    row = conn.execute(
        """SELECT a.* FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           WHERE l.tenant='Tessellate Labs' LIMIT 1""").fetchone()
    import json
    findings = json.loads(row["findings"])
    assert not any(f["type"] == "pro_rata" for f in findings)
    assert any(f["type"] in {"excluded_category", "management_fee"} for f in findings)
    assert row["overcharge"] > 0
