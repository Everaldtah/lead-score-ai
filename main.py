"""
Lead Score AI — AI-powered lead scoring for SMB sales teams.
Score inbound leads, prioritize outreach, close more deals.
"""
import os
import sys
import csv
import io
import sqlite3
from typing import Optional, List
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import uvicorn

from src.scorer import rule_based_score, ai_enhanced_score

load_dotenv()

app = FastAPI(
    title="Lead Score AI",
    description="AI-powered lead scoring for SMB sales teams",
    version="1.0.0"
)

DB_PATH = os.getenv("DB_PATH", "leads.db")


# ── Database ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS icps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            target_industries TEXT,
            min_employees INTEGER,
            max_employees INTEGER,
            target_titles TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            icp_id INTEGER,
            name TEXT NOT NULL,
            email TEXT,
            company TEXT,
            job_title TEXT,
            industry TEXT,
            company_employees INTEGER,
            website TEXT,
            email_opens INTEGER DEFAULT 0,
            page_visits INTEGER DEFAULT 0,
            demo_requested INTEGER DEFAULT 0,
            form_filled INTEGER DEFAULT 0,
            content_downloads INTEGER DEFAULT 0,
            notes TEXT,
            total_score INTEGER,
            tier TEXT,
            recommendation TEXT,
            ai_enhanced INTEGER DEFAULT 0,
            ai_reasoning TEXT,
            talking_points TEXT,
            score_breakdown TEXT,
            scored_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (icp_id) REFERENCES icps(id)
        );
    """)
    conn.commit()
    conn.close()


init_db()


# ── Schemas ───────────────────────────────────────────────────────────────────

class LeadCreate(BaseModel):
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    job_title: Optional[str] = None
    industry: Optional[str] = None
    company_employees: Optional[int] = None
    website: Optional[str] = None
    email_opens: int = 0
    page_visits: int = 0
    demo_requested: bool = False
    form_filled: bool = False
    content_downloads: int = 0
    notes: Optional[str] = None
    icp_id: Optional[int] = None
    use_ai: bool = False


class ICPCreate(BaseModel):
    name: str
    target_industries: Optional[str] = None
    min_employees: Optional[int] = None
    max_employees: Optional[int] = None
    target_titles: Optional[str] = None


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html><body style="font-family:Arial;max-width:700px;margin:60px auto;padding:20px">
    <h1>🎯 Lead Score AI</h1>
    <p>AI-powered lead scoring for SMB sales teams.</p>
    <h3>Quick Start</h3>
    <ol>
      <li>POST /leads — submit a lead to score</li>
      <li>GET /leads?tier=hot — get prioritized leads</li>
      <li>POST /leads/bulk-csv — upload CSV of leads</li>
      <li>GET /leads/export — download scored CSV</li>
    </ol>
    <p><a href="/docs">API Docs →</a></p>
    </body></html>"""


@app.post("/icps", status_code=201)
def create_icp(icp: ICPCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO icps (name, target_industries, min_employees, max_employees, target_titles) VALUES (?,?,?,?,?)",
        (icp.name, icp.target_industries, icp.min_employees, icp.max_employees, icp.target_titles)
    )
    conn.commit()
    row = dict(conn.execute("SELECT * FROM icps WHERE id=?", (cur.lastrowid,)).fetchone())
    conn.close()
    return row


@app.get("/icps")
def list_icps():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM icps").fetchall()]
    conn.close()
    return rows


@app.post("/leads", status_code=201)
async def score_lead(lead: LeadCreate):
    lead_dict = lead.model_dump()
    use_ai = lead_dict.pop("use_ai", False)

    # Compute score
    rule_score = rule_based_score(lead_dict)
    if use_ai:
        final_score = await ai_enhanced_score(lead_dict, rule_score)
    else:
        final_score = {**rule_score, "ai_enhanced": False}

    import json
    conn = get_db()
    cur = conn.execute("""
        INSERT INTO leads (icp_id, name, email, company, job_title, industry, company_employees,
        website, email_opens, page_visits, demo_requested, form_filled, content_downloads, notes,
        total_score, tier, recommendation, ai_enhanced, ai_reasoning, talking_points, score_breakdown, scored_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))
    """, (
        lead_dict.get("icp_id"), lead_dict["name"], lead_dict.get("email"), lead_dict.get("company"),
        lead_dict.get("job_title"), lead_dict.get("industry"), lead_dict.get("company_employees"),
        lead_dict.get("website"), lead_dict.get("email_opens", 0), lead_dict.get("page_visits", 0),
        int(lead_dict.get("demo_requested", False)), int(lead_dict.get("form_filled", False)),
        lead_dict.get("content_downloads", 0), lead_dict.get("notes"),
        final_score["total_score"], final_score["tier"], final_score["recommendation"],
        int(final_score.get("ai_enhanced", False)), final_score.get("ai_reasoning", ""),
        json.dumps(final_score.get("talking_points", [])),
        json.dumps(final_score.get("breakdown", {})),
    ))
    conn.commit()
    lead_id = cur.lastrowid
    conn.close()

    return {"id": lead_id, **final_score}


@app.get("/leads")
def list_leads(tier: Optional[str] = None, limit: int = 50, offset: int = 0):
    conn = get_db()
    q = "SELECT * FROM leads WHERE 1=1"
    params = []
    if tier:
        q += " AND tier=?"; params.append(tier)
    q += " ORDER BY total_score DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    rows = [dict(r) for r in conn.execute(q, params).fetchall()]
    conn.close()
    return rows


@app.get("/leads/{lead_id}")
def get_lead(lead_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Lead not found")
    return dict(row)


@app.post("/leads/bulk-csv")
async def bulk_score_csv(file: UploadFile = File(...)):
    """
    Upload a CSV with columns: name,email,company,job_title,industry,company_employees,notes
    Returns scored results.
    """
    content = await file.read()
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    results = []

    for row in reader:
        lead_dict = {
            "name": row.get("name", "Unknown"),
            "email": row.get("email"),
            "company": row.get("company"),
            "job_title": row.get("job_title"),
            "industry": row.get("industry"),
            "company_employees": int(row["company_employees"]) if row.get("company_employees", "").isdigit() else None,
            "notes": row.get("notes"),
        }
        score = rule_based_score(lead_dict)
        results.append({**lead_dict, **score})

    # Sort by score descending
    results.sort(key=lambda x: x["total_score"], reverse=True)
    return {"total": len(results), "leads": results}


@app.get("/leads/export/csv")
def export_leads_csv(tier: Optional[str] = None):
    """Export scored leads as CSV."""
    conn = get_db()
    q = "SELECT * FROM leads WHERE 1=1"
    params = []
    if tier:
        q += " AND tier=?"; params.append(tier)
    q += " ORDER BY total_score DESC"
    rows = [dict(r) for r in conn.execute(q, params).fetchall()]
    conn.close()

    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=scored_leads.csv"}
    )


@app.get("/stats")
def stats():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) as c FROM leads").fetchone()["c"]
    by_tier = {row["tier"]: row["cnt"] for row in conn.execute(
        "SELECT tier, COUNT(*) as cnt FROM leads GROUP BY tier"
    ).fetchall()}
    avg_score = conn.execute("SELECT AVG(total_score) as avg FROM leads").fetchone()["avg"]
    conn.close()
    return {
        "total_leads": total,
        "by_tier": by_tier,
        "avg_score": round(avg_score or 0, 1),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8002")), reload=True)
