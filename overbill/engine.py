"""The audit: recompute what each tenant should have been billed.

Every rule produces a finding with an amount, the lease term it rests on and a
plain-language explanation, so the letter and the working paper are the same
object.
"""
from __future__ import annotations

from .config import CATEGORIES, DEFAULT_EXCLUSIONS
from .db import j, now, uj


def _round(x: float) -> float:
    return round(float(x) + 0.0, 2)


def allowable_expenses(items: list[dict], exclusions: list[str], mgmt_cap_pct: float | None) -> tuple[float, list[dict]]:
    """Total expenses that may be passed through, plus the adjustments made."""
    adjustments = []
    total = 0.0
    for item in items:
        amount = float(item["amount"])
        category = item["category"]
        if category in exclusions:
            adjustments.append({
                "type": "excluded_category",
                "category": category,
                "amount": _round(amount),
                "explanation": f"{CATEGORIES.get(category, category)} is excluded from CAM by the lease.",
            })
            continue
        if category == "management" and mgmt_cap_pct:
            # Management fee may only be charged on allowable CAM, at the capped rate.
            continue
        total += amount
    if mgmt_cap_pct:
        fee = _round(total * mgmt_cap_pct / 100.0)
        charged = next((float(i["amount"]) for i in items if i["category"] == "management"), 0.0)
        total += fee
        if charged and abs(charged - fee) > 0.5:
            adjustments.append({
                "type": "management_fee",
                "amount": _round(charged - fee),
                "explanation": (
                    f"Management fee billed at ${charged:,.2f} but the lease caps it at {mgmt_cap_pct:g}% of "
                    f"allowable CAM, which is ${fee:,.2f}."
                ),
            })
    return _round(total), adjustments


def audit_billing(conn, billing_id: int) -> dict:
    row = conn.execute(
        """SELECT b.*, s.year, s.property_id, s.total_expenses, l.tenant, l.sf, l.pro_rata_billed, l.cap_pct,
                  l.cap_type, l.base_year, l.mgmt_fee_pct, l.exclusions, l.lease_ref, p.name AS property_name,
                  p.rentable_sf
           FROM billings b
           JOIN statements s ON s.id = b.statement_id
           JOIN leases l ON l.id = b.lease_id
           JOIN properties p ON p.id = s.property_id
           WHERE b.id = ?""",
        (billing_id,),
    ).fetchone()
    if not row:
        raise ValueError("billing not found")
    b = dict(row)
    items = [dict(i) for i in conn.execute("SELECT * FROM line_items WHERE statement_id=?", (b["statement_id"],))]
    exclusions = uj(b["exclusions"], []) or []
    findings: list[dict] = []

    allowable, adjustments = allowable_expenses(items, exclusions, b["mgmt_fee_pct"])
    findings.extend(adjustments)

    # Pro-rata share: recompute from square footage rather than trusting the bill.
    expected_share = round(b["sf"] / (b["rentable_sf"] or 1), 6)
    billed_share = float(b["share_billed"] or b["pro_rata_billed"] or 0)
    if billed_share and abs(billed_share - expected_share) > 0.0005:
        delta = _round((billed_share - expected_share) * allowable)
        if delta > 0:
            findings.append({
                "type": "pro_rata",
                "amount": delta,
                "explanation": (
                    f"Share billed at {billed_share:.4%} but the suite is {b['sf']:,} of {b['rentable_sf']:,} "
                    f"rentable square feet ({expected_share:.4%})."
                ),
            })

    # Cap: the lease limits the year-over-year increase per square foot.
    if b["cap_pct"] and b["cap_type"] != "none":
        prior = conn.execute(
            """SELECT a.expected_amount, l.sf FROM audits a JOIN billings bb ON bb.id = a.billing_id
               JOIN leases l ON l.id = bb.lease_id JOIN statements s ON s.id = bb.statement_id
               WHERE bb.lease_id = ? AND s.year = ?""",
            (b["lease_id"], b["year"] - 1),
        ).fetchone()
        if prior and prior["expected_amount"]:
            prior_psf = prior["expected_amount"] / (prior["sf"] or 1)
            cap_psf = prior_psf * (1 + b["cap_pct"] / 100.0)
            cap_total = _round(cap_psf * b["sf"])
            expected_from_cap = _round(cap_total)
            share_amount = _round(expected_share * allowable)
            if expected_from_cap < share_amount:
                findings.append({
                    "type": "cap",
                    "amount": _round(share_amount - expected_from_cap),
                    "explanation": (
                        f"Lease caps the annual increase at {b['cap_pct']:g}% ({b['cap_type'].replace('_',' ')}); "
                        f"the cap allows ${expected_from_cap:,.2f} against a computed ${share_amount:,.2f}."
                    ),
                })
                allowable = _round(expected_from_cap / expected_share) if expected_share else allowable

    expected = _round(expected_share * allowable)
    billed = _round(float(b["amount_billed"]))
    overcharge = _round(billed - expected)

    if overcharge > 0 and not any(f["type"] in {"pro_rata", "cap", "management_fee", "excluded_category"} for f in findings):
        findings.append({
            "type": "arithmetic",
            "amount": overcharge,
            "explanation": "The billed amount does not match the recomputed share of allowable expenses.",
        })
    if overcharge < 0:
        findings.append({
            "type": "underbilled",
            "amount": overcharge,
            "explanation": "The recomputed amount is higher than what was billed; check before raising it.",
        })

    result = {
        "billing_id": billing_id,
        "tenant": b["tenant"],
        "property": b["property_name"],
        "year": b["year"],
        "sf": b["sf"],
        "share_expected": expected_share,
        "share_billed": billed_share,
        "allowable": allowable,
        "statement_total": _round(b["total_expenses"] or 0),
        "expected": expected,
        "billed": billed,
        "overcharge": overcharge,
        "findings": findings,
        "lease_ref": b["lease_ref"],
    }
    conn.execute(
        """INSERT INTO audits (billing_id, year, expected_amount, billed_amount, overcharge, findings, status, created_at)
           VALUES (?,?,?,?,?,?, 'open', ?)
           ON CONFLICT DO NOTHING""",
        (billing_id, b["year"], expected, billed, overcharge, j(findings), now()),
    )
    conn.commit()
    return result


def run_all(conn, property_id: int | None = None) -> dict:
    sql = "SELECT b.id FROM billings b JOIN statements s ON s.id=b.statement_id WHERE 1=1"
    params: list = []
    if property_id:
        sql += " AND s.property_id = ?"
        params.append(property_id)
    ids = [r["id"] for r in conn.execute(sql, params)]
    results = []
    for billing_id in ids:
        conn.execute("DELETE FROM audits WHERE billing_id=?", (billing_id,))
        results.append(audit_billing(conn, billing_id))
    conn.commit()
    total = _round(sum(r["overcharge"] for r in results if r["overcharge"] > 0))
    return {"audits": len(results), "overcharge": total, "results": results}


def summary(conn) -> dict:
    rows = [dict(r) for r in conn.execute(
        """SELECT a.*, l.tenant, s.year, p.name AS property_name, b.amount_billed
           FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           JOIN statements s ON s.id=b.statement_id JOIN properties p ON p.id=s.property_id
           ORDER BY a.overcharge DESC""")]
    for r in rows:
        r["findings"] = uj(r["findings"], [])
    positive = [r for r in rows if r["overcharge"] > 0]
    by_type: dict[str, dict] = {}
    for r in rows:
        for f in r["findings"]:
            if f["amount"] <= 0:
                continue
            bucket = by_type.setdefault(f["type"], {"type": f["type"], "amount": 0.0, "count": 0})
            bucket["amount"] = _round(bucket["amount"] + f["amount"])
            bucket["count"] += 1
    return {
        "totals": {
            "audits": len(rows),
            "billed": _round(sum(r["billed_amount"] for r in rows)),
            "expected": _round(sum(r["expected_amount"] for r in rows)),
            "overcharge": _round(sum(r["overcharge"] for r in positive)),
            "tenants_overcharged": len(positive),
            "recovered": _round(sum(r["overcharge"] for r in rows if r["status"] == "recovered")),
        },
        "audits": rows,
        "by_type": sorted(by_type.values(), key=lambda x: -x["amount"]),
    }
