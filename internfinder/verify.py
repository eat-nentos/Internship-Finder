import re

from .models import JobPosting
from .tinyfish import TinyFishClient

_CLOSED = re.compile(r"no longer accepting|position (?:has been )?filled|applications? (?:are )?closed|this (?:job|position) is closed", re.I)


def verify_top(postings: list[JobPosting], client: TinyFishClient, top_n: int = 10) -> list[JobPosting]:
    to_verify = postings[:top_n]
    if not to_verify:
        return postings
    fetched = client.fetch([p.url for p in to_verify])
    by_url = {f["url"]: f for f in fetched}
    for p in to_verify:
        page = by_url.get(p.url)
        if not page or not page.get("ok") or page.get("blocked"):
            p.status = "unverified"
            p.status_confidence = 0.0
            continue
        html = page.get("html") or page.get("markdown") or ""
        # Strip tags cheaply for the check.
        text = re.sub(r"<[^>]+>", " ", html)
        if _CLOSED.search(text):
            p.status = "closed"
            p.status_confidence = 0.9
        elif p.title.lower() in text.lower():
            p.status = "open"
            p.status_confidence = 0.7
        else:
            p.status = "unverified"
            p.status_confidence = 0.3
    return postings