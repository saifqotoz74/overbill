from __future__ import annotations

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import engine, letters
from .config import CATEGORIES, WEB
from .db import connect, init, uj
from .seed import seed as seed_demo

app = FastAPI(title="Overbill", version="0.1.0", docs_url="/api/docs")


def db():
    conn = connect()
    init(conn)
    return conn


@app.get("/api/overview")
def overview():
    conn = db()
    data = engine.summary(conn)
    return {**data, "categories": CATEGORIES}


@app.get("/api/properties")
def properties():
    conn = db()
    out = []
    for p in conn.execute("SELECT * FROM properties ORDER BY name"):
        d = dict(p)
        d["leases"] = [dict(l) for l in conn.execute(
            "SELECT id, tenant, suite, sf, cap_pct, cap_type, base_year, mgmt_fee_pct, lease_ref FROM leases WHERE property_id=? ORDER BY suite",
            (p["id"],))]
        for l in d["leases"]:
            l["exclusions"] = uj(l["exclusions"] if "exclusions" in l else "[]", [])
        out.append(d)
    return {"properties": out}


@app.get("/api/audits")
def audits(status: str | None = None):
    conn = db()
    data = engine.summary(conn)
    rows = data["audits"]
    if status and status != "all":
        rows = [r for r in rows if r["status"] == status]
    return {"audits": rows, "by_type": data["by_type"], "totals": data["totals"]}


@app.get("/api/audits/{audit_id}")
def audit_detail(audit_id: int):
    conn = db()
    row = conn.execute(
        """SELECT a.*, l.tenant, l.suite, l.sf, l.lease_ref, l.cap_pct, l.cap_type, l.mgmt_fee_pct,
                  s.year, p.name AS property_name, p.city, b.amount_billed, b.share_billed
           FROM audits a JOIN billings b ON b.id=a.billing_id JOIN leases l ON l.id=b.lease_id
           JOIN statements s ON s.id=b.statement_id JOIN properties p ON p.id=s.property_id WHERE a.id=?""",
        (audit_id,)).fetchone()
    if not row:
        raise HTTPException(404, "audit not found")
    out = dict(row)
    out["findings"] = uj(out["findings"], [])
    out["exclusions"] = uj(
        conn.execute("SELECT exclusions FROM leases WHERE id=(SELECT lease_id FROM billings WHERE id=?)",
                     (row["billing_id"],)).fetchone()["exclusions"], [])
    out["letter"] = dict(conn.execute("SELECT id, sent_at, response FROM letters WHERE audit_id=?", (audit_id,)).fetchone() or {}) or None
    items = [dict(i) for i in conn.execute(
        "SELECT * FROM line_items WHERE statement_id=(SELECT statement_id FROM billings WHERE id=?)",
        (row["billing_id"],))]
    out["line_items"] = items
    return out


@app.post("/api/run")
def run(property_id: int | None = None):
    conn = db()
    result = engine.run_all(conn, property_id)
    return {"audits": result["audits"], "overcharge": result["overcharge"]}


@app.post("/api/audits/{audit_id}/letter")
def make_letter(audit_id: int):
    conn = db()
    try:
        return letters.create(conn, audit_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/api/letters/{letter_id}", response_class=PlainTextResponse)
def letter_text(letter_id: int):
    conn = db()
    row = conn.execute("SELECT body FROM letters WHERE id=?", (letter_id,)).fetchone()
    if not row:
        raise HTTPException(404, "letter not found")
    return row["body"]


@app.post("/api/letters/{letter_id}/mark")
def mark_letter(letter_id: int, payload: dict = Body(...)):
    conn = db()
    try:
        return letters.mark(conn, letter_id, payload.get("action", "sent"), payload.get("note", ""))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/seed")
def seed():
    conn = db()
    result = seed_demo(conn)
    engine.run_all(conn)
    return result


@app.get("/api/events")
def events(limit: int = 100):
    conn = db()
    return {"events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]}


@app.get("/")
def index():
    return FileResponse(Path(WEB) / "index.html")


app.mount("/static", StaticFiles(directory=str(WEB)), name="static")
