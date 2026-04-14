# 🎯 Lead Score AI

> AI-powered lead scoring for SMB sales teams — stop guessing, start closing.

## The Problem

SMB sales teams receive dozens of inbound leads weekly and have no systematic way to prioritize them. They rely on gut instinct, waste time on low-value prospects, and miss hot leads buried in their inbox. Enterprise tools like Salesforce Einstein cost $75+/user/month and require massive data histories to train.

**Lead Score AI** gives SMB sales teams instant, explainable lead scores using a weighted ICP-matching algorithm enhanced by Claude AI — so they know exactly who to call first, why, and what to say.

## Features

- **Multi-Signal Scoring** — weighs company size, industry fit, job title seniority, and engagement
- **AI-Enhanced Reasoning** — Claude analyzes lead notes/context to adjust scores and generate talking points
- **Bulk CSV Import** — score hundreds of leads at once from any CRM export
- **CSV Export** — pipe scored leads back into your CRM or spreadsheet
- **ICP Configuration** — define your Ideal Customer Profile to tune scoring weights
- **Tier Classification** — auto-classifies as hot / warm / cool / cold
- **Prioritized Lead Queue** — always see your best leads first
- **Stats Dashboard** — pipeline health at a glance

## Tech Stack

- **Python 3.11+** / FastAPI
- **SQLite** (zero-config)
- **Anthropic Claude** (optional AI enhancement via claude-haiku-4-5-20251001)
- **httpx** (async HTTP)

## Installation

```bash
git clone https://github.com/Everaldtah/lead-score-ai
cd lead-score-ai
pip install -r requirements.txt
cp .env.example .env
# Optionally add ANTHROPIC_API_KEY for AI scoring
python main.py
```

API at `http://localhost:8002`, docs at `http://localhost:8002/docs`

## Usage

### Score a single lead
```bash
curl -X POST http://localhost:8002/leads \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Sarah Chen",
    "company": "TechStartup",
    "job_title": "CEO",
    "industry": "SaaS",
    "company_employees": 85,
    "demo_requested": true,
    "use_ai": true
  }'
```

Response:
```json
{
  "id": 1,
  "total_score": 88,
  "tier": "hot",
  "recommendation": "Reach out within 24 hours. High conversion probability.",
  "ai_reasoning": "CEO of an 85-person SaaS company who requested a demo...",
  "talking_points": ["Mention ROI from similar SaaS companies", "Address their HubSpot replacement timeline"]
}
```

### Bulk score from CSV
```bash
curl -X POST http://localhost:8002/leads/bulk-csv \
  -F "file=@your_leads.csv"
```

CSV format: `name,email,company,job_title,industry,company_employees,notes`

### Get prioritized hot leads
```bash
curl http://localhost:8002/leads?tier=hot
```

### Export as CSV
```bash
curl http://localhost:8002/leads/export/csv -o scored_leads.csv
```

### Run demo
```bash
python main.py &
python demo.py
```

## Scoring Model

| Signal | Weight | Description |
|--------|--------|-------------|
| Industry fit | 30% | How well the industry matches your ICP |
| Title seniority | 25% | Decision-making authority of the contact |
| Company size | 25% | Employee count vs ideal range (50-500) |
| Engagement | 20% | Demo requests, page visits, email opens |

## Monetization Model

| Tier | Price | Features |
|------|-------|----------|
| Free | $0/mo | 50 leads/month, rule-based only |
| Pro | $39/mo | Unlimited leads, AI scoring, CSV import/export |
| Team | $99/mo | 5 seats, CRM integrations (Hubspot, Salesforce) |
| Enterprise | Custom | Custom ICP training, Slack alerts, Webhooks |

**Target market:** 6M+ SMBs with sales teams. SDR tools market = $3.2B by 2026.
