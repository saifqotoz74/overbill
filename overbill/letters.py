"""The dispute letter: findings, the lease term each rests on, and the demand."""
from __future__ import annotations

from datetime import date

from .db import now, uj


def build_letter(conn, audit_id: int) -> dict:
    row = conn.execute(
        """SELECT a.*, l.tenant, l.suite, l.sf, l.lease_ref, s.year, p.name AS property_name, p.city,
                  b.amount_billed
           FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           JOIN statements s ON s.id=b.statement_id JOIN properties p ON p.id=s.property_id
           WHERE a.id=?""", (audit_id,)).fetchone()
    if not row:
        raise ValueError("audit not found")
    a = dict(row)
    findings = [f for f in (uj(a["findings"], []) or []) if f["amount"] > 0]
    total = round(sum(f["amount"] for f in findings), 2)
    lines = [
        f"**Re: {a['year']} CAM reconciliation — {a['property_name']}, Suite {a['suite']}**",
        "",
        f"We have reviewed the {a['year']} operating expense reconciliation for Suite {a['suite']} "
        f"({a['sf']:,} rentable square feet) at {a['property_name']}.",
        "",
        f"The statement bills ${a['amount_billed']:,.2f}. Applying the terms of {a['lease_ref'] or 'the lease'} to the "
        f"expenses listed on the statement, the amount properly chargeable to the premises is "
        f"${a['expected_amount']:,.2f}.",
        "",
        "The difference arises from the following items:",
        "",
    ]
    for i, f in enumerate(findings, 1):
        lines.append(f"{i}. {f['explanation']} — ${f['amount']:,.2f}")
    lines += [
        "",
        f"We therefore request a credit of ${total:,.2f} against the next rent invoice, or a revised reconciliation "
        f"supporting the amount billed.",
        "",
        "Please respond within 30 days.",
        "",
        f"{date.today().isoformat()}",
    ]
    return {
        "audit_id": audit_id,
        "tenant": a["tenant"],
        "total": total,
        "body": "\n".join(lines),
    }


def create(conn, audit_id: int, actor: str = "analyst") -> dict:
    existing = conn.execute("SELECT id FROM letters WHERE audit_id=?", (audit_id,)).fetchone()
    if existing:
        return {"id": existing["id"], "existing": True}
    built = build_letter(conn, audit_id)
    cur = conn.execute(
        "INSERT INTO letters (audit_id, body, created_at) VALUES (?,?,?)",
        (audit_id, built["body"], now()),
    )
    conn.execute("INSERT INTO events (ts, actor, action, entity, detail) VALUES (?,?,?,?,?)",
                 (now(), actor, "letter.create", f"audit:{audit_id}", str(built["total"])))
    conn.commit()
    return {"id": cur.lastrowid, "existing": False, **built}


def mark(conn, letter_id: int, action: str, note: str = "", actor: str = "analyst") -> dict:
    if action not in {"sent", "recovered", "rejected"}:
        raise ValueError("action must be sent, recovered or rejected")
    row = conn.execute("SELECT * FROM letters WHERE id=?", (letter_id,)).fetchone()
    if not row:
        raise ValueError("letter not found")
    if action == "sent":
        conn.execute("UPDATE letters SET sent_at=? WHERE id=?", (now(), letter_id))
    else:
        conn.execute("UPDATE letters SET response=? WHERE id=?", (f"{action}: {note}".strip(": "), letter_id))
        conn.execute("UPDATE audits SET status=? WHERE id=?", (action, row["audit_id"]))
    conn.execute("INSERT INTO events (ts, actor, action, entity, detail) VALUES (?,?,?,?,?)",
                 (now(), actor, f"letter.{action}", f"letter:{letter_id}", note))
    conn.commit()
    return {"id": letter_id, "action": action}
