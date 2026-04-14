"""
Lead scoring engine — rule-based + optional AI scoring via Claude.
"""
import os
import json
import re
from typing import Optional
import httpx

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Weight configuration
W_COMPANY_SIZE = int(os.getenv("WEIGHT_COMPANY_SIZE", "25"))
W_INDUSTRY_FIT = int(os.getenv("WEIGHT_INDUSTRY_FIT", "30"))
W_ENGAGEMENT = int(os.getenv("WEIGHT_ENGAGEMENT", "20"))
W_TITLE_SENIORITY = int(os.getenv("WEIGHT_TITLE_SENIORITY", "25"))

# Industry fit map — customize per your ICP
HIGH_FIT_INDUSTRIES = {
    "saas", "software", "technology", "fintech", "healthcare tech", "edtech",
    "ecommerce", "marketplaces", "digital agency", "consulting"
}
MEDIUM_FIT_INDUSTRIES = {
    "retail", "finance", "banking", "insurance", "media", "real estate",
    "manufacturing", "logistics", "hr", "legal"
}

# Title seniority map
C_LEVEL_TITLES = {"ceo", "cto", "coo", "cpo", "cfo", "founder", "co-founder", "president", "owner"}
VP_TITLES = {"vp", "vice president", "svp", "evp", "head of", "director"}
MANAGER_TITLES = {"manager", "lead", "principal", "senior manager"}


def score_company_size(employees: Optional[int]) -> int:
    """Score 0-100 based on company size (sweet spot: 50-500)."""
    if not employees or employees <= 0:
        return 30  # unknown — neutral
    if 50 <= employees <= 500:
        return 100
    if 10 <= employees < 50:
        return 65
    if 500 < employees <= 2000:
        return 80
    if employees > 2000:
        return 50  # Enterprise — long sales cycle
    return 20  # Solo/micro — unlikely to pay


def score_industry_fit(industry: Optional[str]) -> int:
    """Score industry fit against ICP."""
    if not industry:
        return 30
    lower = industry.lower()
    for kw in HIGH_FIT_INDUSTRIES:
        if kw in lower:
            return 100
    for kw in MEDIUM_FIT_INDUSTRIES:
        if kw in lower:
            return 60
    return 25


def score_title_seniority(title: Optional[str]) -> int:
    """Score decision-making power based on job title."""
    if not title:
        return 30
    lower = title.lower()
    for t in C_LEVEL_TITLES:
        if t in lower:
            return 100
    for t in VP_TITLES:
        if t in lower:
            return 80
    for t in MANAGER_TITLES:
        if t in lower:
            return 55
    return 30


def score_engagement(
    email_opens: int = 0,
    page_visits: int = 0,
    demo_requested: bool = False,
    form_filled: bool = False,
    content_downloads: int = 0,
) -> int:
    """Score engagement signals."""
    score = 0
    if demo_requested:
        score += 50
    if form_filled:
        score += 20
    score += min(email_opens * 3, 15)
    score += min(page_visits * 2, 10)
    score += min(content_downloads * 5, 5)
    return min(score, 100)


def rule_based_score(lead: dict) -> dict:
    """Compute weighted rule-based lead score."""
    s_size = score_company_size(lead.get("company_employees"))
    s_industry = score_industry_fit(lead.get("industry"))
    s_title = score_title_seniority(lead.get("job_title"))
    s_engagement = score_engagement(
        email_opens=lead.get("email_opens", 0),
        page_visits=lead.get("page_visits", 0),
        demo_requested=lead.get("demo_requested", False),
        form_filled=lead.get("form_filled", False),
        content_downloads=lead.get("content_downloads", 0),
    )

    weighted_score = (
        s_size * W_COMPANY_SIZE / 100 +
        s_industry * W_INDUSTRY_FIT / 100 +
        s_title * W_TITLE_SENIORITY / 100 +
        s_engagement * W_ENGAGEMENT / 100
    )

    total = round(weighted_score)

    if total >= 75:
        tier = "hot"
        recommendation = "Reach out within 24 hours. High conversion probability."
    elif total >= 50:
        tier = "warm"
        recommendation = "Schedule a follow-up this week. Good fit, moderate intent."
    elif total >= 30:
        tier = "cool"
        recommendation = "Add to nurture sequence. Monitor for engagement signals."
    else:
        tier = "cold"
        recommendation = "Low priority. Focus on higher-scored leads first."

    return {
        "total_score": total,
        "tier": tier,
        "recommendation": recommendation,
        "breakdown": {
            "company_size": {"raw": s_size, "weighted": round(s_size * W_COMPANY_SIZE / 100)},
            "industry_fit": {"raw": s_industry, "weighted": round(s_industry * W_INDUSTRY_FIT / 100)},
            "title_seniority": {"raw": s_title, "weighted": round(s_title * W_TITLE_SENIORITY / 100)},
            "engagement": {"raw": s_engagement, "weighted": round(s_engagement * W_ENGAGEMENT / 100)},
        }
    }


async def ai_enhanced_score(lead: dict, rule_score: dict) -> dict:
    """
    Optionally enhance scoring with Claude AI for nuanced reasoning.
    Falls back to rule-based if no API key.
    """
    if not ANTHROPIC_API_KEY:
        return {**rule_score, "ai_enhanced": False, "ai_reasoning": "AI scoring disabled (no API key)"}

    prompt = f"""You are a B2B sales analyst. Analyze this lead and provide a score adjustment and reasoning.

Lead data:
- Name: {lead.get('name', 'N/A')}
- Company: {lead.get('company', 'N/A')}
- Job title: {lead.get('job_title', 'N/A')}
- Industry: {lead.get('industry', 'N/A')}
- Company size: {lead.get('company_employees', 'N/A')} employees
- Notes/context: {lead.get('notes', 'None')}
- Website: {lead.get('website', 'N/A')}

Rule-based score: {rule_score['total_score']}/100 (tier: {rule_score['tier']})
Breakdown: {json.dumps(rule_score['breakdown'])}

Tasks:
1. Provide an adjusted final score (0-100) based on any signals in the notes/website/context
2. Give a 2-3 sentence reasoning for the adjusted score
3. List 1-2 specific talking points for the sales rep

Respond in JSON: {{"adjusted_score": number, "reasoning": "string", "talking_points": ["string", "string"]}}"""

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": ANTHROPIC_API_KEY,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": "claude-haiku-4-5-20251001",
                    "max_tokens": 512,
                    "messages": [{"role": "user", "content": prompt}],
                }
            )
            resp.raise_for_status()
            content = resp.json()["content"][0]["text"]
            # Extract JSON from response
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                ai_data = json.loads(match.group())
                return {
                    **rule_score,
                    "total_score": ai_data.get("adjusted_score", rule_score["total_score"]),
                    "ai_enhanced": True,
                    "ai_reasoning": ai_data.get("reasoning", ""),
                    "talking_points": ai_data.get("talking_points", []),
                    "rule_score": rule_score["total_score"],
                }
    except Exception as e:
        print(f"[AI Scoring] Error: {e}")

    return {**rule_score, "ai_enhanced": False, "ai_reasoning": f"AI unavailable: {str(e)[:80]}"}
