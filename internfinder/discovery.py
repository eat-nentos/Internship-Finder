import re
from urllib.parse import urlparse
from .models import Profile

# Domains that block bots
_BOARDS = {"linkedin.com", "indeed.com", "glassdoor.com", "naukri.com", "internshala.com", 
           "monster.com", "ziprecruiter.com", "simplyhired.com", "wellfound.com", "angel.co"}

AUTHORITY = {"official": 4, "ats": 4, "job_board": 2, "unknown": 1}

def build_queries(profile: Profile) -> list[str]:
    roles = profile.roles or ["software engineer"]
    queries = []
    for role in roles:
        for loc in (profile.locations or ["India"]):
            queries.append(f"{role} internship {loc} apply")
    for company in profile.target_companies:
        queries.append(f"{company} internship careers")
    
    seen, out = set(), []
    for q in queries:
        if q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out[:5]

def extract_company(title: str) -> str:
    """Heuristic to pull company name out of titles like 'SWE Intern at Google' or 'Data Intern - Stripe'"""
    for sep in [" at ", " - ", " | ", " @ "]:
        if sep in title:
            parts = title.split(sep)
            company = parts[-1].strip()
            # Clean up common suffixes
            company = re.sub(r"(?i)\b(inc|llc|ltd|corp|corporation|technologies|pvt)\b", "", company).strip()
            return company
    return ""

def classify(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if any(host == d or host.endswith("." + d) for d in _BOARDS):
        return "job_board"
    return "official"

def collect_candidates(results: list[dict], profile: Profile, cap: int) -> tuple[list[dict], list[str]]:
    """
    Returns a tuple: (good_candidates, company_search_queries)
    If we find a job board, we extract the company and generate a new query to find their direct site.
    """
    seen: set[str] = set()
    good_candidates = []
    company_search_queries = []

    for r in results:
        url = r.get("url", "")
        if not url or url in seen: continue
        seen.add(url)
        
        source_type = classify(url)
        
        if source_type == "job_board":
            # Don't fetch the job board. Extract the company and search for their site instead.
            company = extract_company(r.get("title", ""))
            if company and len(company) < 30: # Sanity check
                company_search_queries.append(f"{company} careers internship")
        else:
            # It's already a direct or official link
            good_candidates.append({
                "url": url,
                "title": r.get("title", ""),
                "snippet": r.get("snippet", ""),
                "source_type": "official",
            })

    # Deduplicate company queries
    company_search_queries = list(set(company_search_queries))
    
    return good_candidates[:cap], company_search_queries[:5] # Limit to 5 to save time