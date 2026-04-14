"""Demo script — scores a batch of sample leads."""
import requests
import json

BASE = "http://localhost:8002"

sample_leads = [
    {"name": "Sarah Chen", "email": "sarah@techstartup.io", "company": "TechStartup", "job_title": "CEO", "industry": "SaaS", "company_employees": 85, "demo_requested": True, "page_visits": 12, "notes": "Mentioned they're replacing HubSpot"},
    {"name": "Mark Johnson", "email": "mark@acmelegal.com", "company": "Acme Legal", "job_title": "Office Manager", "industry": "Legal", "company_employees": 12, "email_opens": 2},
    {"name": "Priya Patel", "email": "priya@finscale.com", "company": "FinScale", "job_title": "VP of Sales", "industry": "Fintech", "company_employees": 250, "form_filled": True, "email_opens": 8, "page_visits": 5},
    {"name": "Tom Williams", "email": "tom@shopify-store.com", "company": "Tom's Gadgets", "job_title": "Owner", "industry": "eCommerce", "company_employees": 3, "page_visits": 1},
    {"name": "Lisa Rodriguez", "email": "lisa@healthtech.ai", "company": "HealthTech AI", "job_title": "CTO", "industry": "Healthcare Tech", "company_employees": 120, "demo_requested": True, "content_downloads": 2, "notes": "Actively evaluating tools, 30-day trial requested"},
]

print("=== Lead Score AI Demo ===\n")
print(f"{'Name':<20} {'Company':<20} {'Title':<20} {'Score':>6} {'Tier':<8} Recommendation")
print("-" * 95)

for lead in sample_leads:
    r = requests.post(f"{BASE}/leads", json=lead)
    r.raise_for_status()
    result = r.json()
    print(f"{lead['name']:<20} {lead.get('company','N/A'):<20} {lead.get('job_title','N/A'):<20} {result['total_score']:>6} {result['tier']:<8} {result['recommendation'][:40]}")

print("\n--- Stats ---")
stats = requests.get(f"{BASE}/stats").json()
print(json.dumps(stats, indent=2))

print(f"\n🔥 Hot leads: curl {BASE}/leads?tier=hot")
print(f"📊 Export:    curl {BASE}/leads/export/csv -o leads.csv")
