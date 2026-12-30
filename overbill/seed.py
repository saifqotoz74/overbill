"""Demo: two properties, ten tenants, two years of statements with planted issues."""
from __future__ import annotations

import random

from .db import j, now


def seed(conn) -> dict:
    rng = random.Random(5)
    props = [
        ("Harbor Point Center", "Oakland, CA", 24000),
        ("Kestrel Office Park", "Austin, TX", 41000),
    ]
    pid = {}
    for name, city, sf in props:
        cur = conn.execute(
            "INSERT INTO properties (name, city, rentable_sf, created_at) VALUES (?,?,?,?)",
            (name, city, sf, now()),
        )
        pid[name] = cur.lastrowid

    tenants = [
        # property, tenant, suite, sf, cap, cap_type, base_year, mgmt%, exclusions, lease_ref
        ("Harbor Point Center", "Bluefin Coffee", "A-1", 1800, 5, "cumulative", None, 4, ["capital", "marketing"], "Lease §4.2, §4.5"),
        ("Harbor Point Center", "Northgate Dental", "A-2", 2400, None, "none", None, 4, ["capital"], "Lease §4.2"),
        ("Harbor Point Center", "Verity Bikes", "A-3", 3200, 4, "non_cumulative", None, 4, ["capital", "legal"], "Lease §4.2, §4.6"),
        ("Harbor Point Center", "Sable Nails", "B-1", 1200, None, "none", None, 4, ["capital"], "Lease §4.2"),
        ("Harbor Point Center", "Copper Kettle Deli", "B-2", 2000, 5, "cumulative", None, 4, ["capital"], "Lease §4.2, §4.5"),
        ("Kestrel Office Park", "Lattice Analytics", "100", 9000, 4, "cumulative", None, 3, ["capital", "marketing"], "Lease §6.1, §6.4"),
        ("Kestrel Office Park", "Marchmont Legal", "200", 6000, None, "none", 2024, 3, ["capital"], "Lease §6.1, §6.7"),
        ("Kestrel Office Park", "Ostrom Design", "300", 4500, 3, "non_cumulative", None, 3, ["capital"], "Lease §6.1"),
        ("Kestrel Office Park", "Pinewood Health", "400", 7500, 4, "cumulative", None, 3, ["capital", "legal"], "Lease §6.1, §6.4"),
        ("Kestrel Office Park", "Tessellate Labs", "500", 3000, None, "none", None, 3, ["capital"], "Lease §6.1"),
    ]
    lease_ids = []
    for (pname, tenant, suite, sf, cap, cap_type, base_year, mgmt, excl, ref) in tenants:
        cur = conn.execute(
            """INSERT INTO leases (property_id, tenant, suite, sf, cap_pct, cap_type, base_year, mgmt_fee_pct,
               exclusions, lease_ref, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (pid[pname], tenant, suite, sf, cap, cap_type, base_year, mgmt, j(excl), ref, now()),
        )
        lease_ids.append((cur.lastrowid, pname, tenant, sf))

    def expenses(total_sf: int, year: int, inflate: float) -> list[dict]:
        base = {
            "taxes": 4.10, "insurance": 1.15, "utilities": 1.40, "repairs": 1.05,
            "landscaping": 0.45, "security": 0.30, "janitorial": 0.85, "admin": 0.25,
        }
        items = []
        for cat, psf in base.items():
            amount = round(psf * total_sf * inflate * rng.uniform(0.95, 1.05), 2)
            items.append({"category": cat, "amount": amount})
        # Planted issues: capital roof project, a marketing spend, and a management fee over the cap.
        items.append({"category": "capital", "amount": round(total_sf * 0.62 * inflate, 2)})
        items.append({"category": "marketing", "amount": round(total_sf * 0.08, 2)})
        items.append({"category": "management", "amount": round(sum(i["amount"] for i in items) * 0.06, 2)})
        return items

    for name, city, sf in props:
        inflate = 1.0
        for year in (2025, 2026):
            items = expenses(sf, year, inflate)
            total = round(sum(i["amount"] for i in items), 2)
            cur = conn.execute(
                "INSERT INTO statements (property_id, year, source, total_expenses, billed_share_note, created_at) VALUES (?,?,?,?,?,?)",
                (pid[name], year, "landlord reconciliation statement", total, "billed share as stated by landlord", now()),
            )
            statement_id = cur.lastrowid
            for item in items:
                conn.execute(
                    "INSERT INTO line_items (statement_id, category, amount, note) VALUES (?,?,?,?)",
                    (statement_id, item["category"], item["amount"], ""),
                )
            for (lease_id, pname, tenant, lsf) in lease_ids:
                if pname != name:
                    continue
                expected_share = lsf / sf
                # Some tenants are billed a padded share, some the correct one.
                billed_share = expected_share * (1.12 if tenant in ("Northgate Dental", "Ostrom Design", "Pinewood Health") else 1.0)
                billed = round(billed_share * total, 2)
                conn.execute(
                    "INSERT INTO billings (statement_id, lease_id, share_billed, amount_billed) VALUES (?,?,?,?)",
                    (statement_id, lease_id, round(billed_share, 6), billed),
                )
            inflate *= 1.07
    conn.commit()
    return {"properties": len(props), "leases": len(lease_ids), "statements": len(props) * 2}
