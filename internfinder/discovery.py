from urllib.parse import urlparse

from .models import Profile

_ATS = {"greenhouse.io", "lever.co", "workday.com", "myworkdayjobs.com", "ashbyhq.com",
        "smartrecruiters.com", "jobvite.com", "icims.com", "taleo.net", "successfactors.com",
        "bamboohr.com", "recruitee.com", "teamtailor.com", "workable.com"}
_BOARDS = {"linkedin.com", "indeed.com", "glassdoor.com", "naukri.com", "internshala.com",
           "wellfound.com", "angel.co", "monster.com", "ziprecruiter.com", "simplyhired.com",
           "dice.com", "ycombinator.com"}

AUTHORITY = {"official": 4, "ats": 4, "job_board": 2, "unknown": 1}


def classify(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if any(host == d or host.endswith("." + d) for d in _ATS):
        return "ats"
    if any(host == d or host.endswith("." + d) for d in _BOARDS):
        return "job_board"
    if host:
        return "official"
    return "unknown"


def build_queries(profile: Profile) -> list[str]:
    roles = profile.roles or ["software engineer"]
    skills = profile.skills[:3]
    queries = []
    
    # Target ATS platforms directly! This bypasses the blocked job boards.
    ats_filter = "(site:boards.greenhouse.io OR site:jobs.lever.co OR site:jobs.ashbyhq.com)"
    
    for role in roles:
        for loc in (profile.locations or ["India"]):
            # Example query: "Software Engineer Intern India (site:boards.greenhouse.io...)"
            queries.append(f"{role} internship {loc} {ats_filter}")
        if skills:
            queries.append(f"{role} intern {' '.join(skills)} {ats_filter}")
            
    for company in profile.target_companies:
        queries.append(f"{company} internship careers")
        
    seen, out = set(), []
    for q in queries:
        if q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out[:5] # Limit to 5 queries to save time


def collect_candidates(results: list[dict], profile: Profile, cap: int) -> list[dict]:
    """Deduplicate by URL, classify, prefer authoritative sources."""
    seen: dict[str, dict] = {}
    for r in results:
        url = r.get("url", "")
        if not url or url in seen:
            continue
        seen[url] = {
            "url": url,
            "title": r.get("title", ""),
            "snippet": r.get("snippet", ""),
            "source_type": classify(url),
        }
    # target-company URLs first, then by authority
    targets = [c.lower() for c in profile.target_companies]

    def rank(c: dict):
        url_l = c["url"].lower()
        is_target = 1 if any(t in url_l for t in targets) else 0
        return (-is_target, -AUTHORITY[c["source_type"]])

    return sorted(seen.values(), key=rank)[:cap]