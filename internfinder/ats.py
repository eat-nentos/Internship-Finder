import httpx
import json
import re
from urllib.parse import urlparse, parse_qs
from .models import JobPosting, NOT_STATED
import os
import json

def fetch_ats_board(provider: str, token: str) -> list[JobPosting]:
    postings = []
    cache_dir = ".cache"
    os.makedirs(cache_dir, exist_ok=True)
    cache_file = os.path.join(cache_dir, f"{provider}_{token}.json")
    
    data = None
    # 1. Try to load from cache first (Record & Replay)
    if os.path.exists(cache_file):
        with open(cache_file, "r") as f:
            data = json.load(f)
    else:
        # 2. If not in cache, fetch it live
        try:
            if provider == "greenhouse":
                url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
            elif provider == "lever":
                url = f"https://api.lever.co/v0/postings/{token}?mode=json"
            elif provider == "ashby":
                url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
                
            r = httpx.get(url, timeout=10)
            if r.status_code == 200:
                data = r.json()
                # Save to cache for the demo!
                with open(cache_file, "w") as f:
                    json.dump(data, f)
        except Exception as e:
            print(f"[!] ATS fetch failed for {provider}/{token}: {e}")

    if not data:
        return []

    # ... rest of the parsing logic (if provider == "greenhouse": ...) ...
def parse_ats_url(url: str) -> tuple[str, str] | None:
    u = urlparse(url)
    host = u.netloc.lower()
    parts = [p for p in u.path.split("/") if p]
    
    if host in ("boards.greenhouse.io", "job-boards.greenhouse.io"):
        token = parse_qs(u.query).get("for", [None])[0] or (parts[0] if parts and parts[0] != "embed" else None)
        return ("greenhouse", token) if token else None
        
    if host == "jobs.lever.co" and parts:
        return ("lever", parts[0])
    if host == "jobs.ashbyhq.com" and parts:
        return ("ashby", parts[0])
        
    return None

def fetch_ats_board(provider: str, token: str) -> list[JobPosting]:
    postings = []
    try:
        if provider == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
            r = httpx.get(url, timeout=10)
            if r.status_code != 200: return []
            
            data = r.json()
            for job in data.get("jobs", []):
                title = job.get("title", "")
                # Internship filter
                if not any(w in title.lower() for w in ["intern", "trainee", "co-op", "apprentice"]):
                    continue
                    
                content = job.get("content", "")
                # Simple HTML strip
                text = re.sub(r"<[^>]+>", " ", content)
                
                postings.append(JobPosting(
                    title=title,
                    company=token.capitalize(),
                    url=job.get("absolute_url", ""),
                    source_url=job.get("absolute_url", ""),
                    source_type="ats_api",
                    location=job.get("location", {}).get("name", NOT_STATED),
                    description=text[:2000],
                    status="open",
                    status_confidence=1.0,
                    evidence={"source": "Greenhouse API"}
                ))

        elif provider == "lever":
            url = f"https://api.lever.co/v0/postings/{token}?mode=json"
            r = httpx.get(url, timeout=10)
            if r.status_code != 200: return []
            
            data = r.json()
            for job in data:

                title = job.get("text", "")
                if not any(w in title.lower() for w in ["intern", "trainee", "co-op", "apprentice"]):
                    continue
                    
                desc = job.get("descriptionPlain", "") + "\n" + job.get("descriptionBody", "")
                text = re.sub(r"<[^>]+>", " ", desc)
                
                postings.append(JobPosting(
                    title=title,
                    company=token.capitalize(),
                    url=job.get("hostedUrl", ""),
                    source_url=job.get("hostedUrl", ""),
                    source_type="ats_api",
                    location=job.get("categories", {}).get("location", NOT_STATED),
                    description=text[:2000],
                    status="open",
                    status_confidence=1.0,
                    evidence={"source": "Lever API"}
                ))
        elif provider == "ashby":
            url = f"https://api.ashbyhq.com/posting-api/job-board/{token}"
            r = httpx.get(url, timeout=10)
            if r.status_code != 200: return []
            
            data = r.json()
            for job in data.get("jobs", []):
                title = job.get("title", "")
                if not any(w in title.lower() for w in ["intern", "trainee", "co-op", "apprentice"]):
                    continue
                
                # Ashby provides plain text description directly
                text = job.get("descriptionPlain", "") or job.get("descriptionHtml", "")
                text = re.sub(r"<[^>]+>", " ", text)
                
                postings.append(JobPosting(
                    title=title,
                    company=token.capitalize(),
                    url=job.get("jobUrl", ""),
                    source_url=job.get("jobUrl", ""),
                    source_type="ats_api",
                    location=job.get("location", NOT_STATED),
                    description=text[:2000],
                    status="open",
                    status_confidence=1.0,
                    evidence={"source": "Ashby API"}
                ))
    except Exception as e:
        print(f"[!] ATS fetch failed for {provider}/{token}: {e}")
        
    return postings