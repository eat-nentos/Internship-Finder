import re
from difflib import SequenceMatcher

from dateutil import parser as dateparser

from .models import JobPosting

_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"


def parse_date(value: str) -> str:
    """Return ISO date, 'rolling', or 'not stated'."""
    if not value or value == "not stated":
        return "not stated"
    v = value.strip()
    if re.search(r"rolling|open until filled|ongoing", v, re.I):
        return "rolling"
    # Try to pull out a date-looking substring.
    m = re.search(rf"(\d{{1,2}}[\s\-/]{_MONTHS}[\s\-/]\d{{2,4}}|{_MONTHS}\s+\d{{1,2}},?\s*\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{2,4}})", v, re.I)
    if not m:
        return "not stated"
    try:
        # dayfirst=True handles Indian / European "15/01/2027".
        return dateparser.parse(m.group(1), dayfirst=True, fuzzy=True).date().isoformat()
    except (ValueError, OverflowError):
        return "not stated"


def _sim(a: str, b: str) -> float:
    return SequenceMatcher(None, (a or "").lower().strip(), (b or "").lower().strip()).ratio()


def _loc_compatible(a: str, b: str) -> bool:
    if a == b:
        return True
    if "not stated" in (a, b):
        return True
    return _sim(a, b) >= 0.6


def _merge(a: JobPosting, b: JobPosting) -> JobPosting:
    """Keep the more authoritative record; record the other URL."""
    if a.source_type == "job_board" and b.source_type != "job_board":
        a, b = b, a
    a.duplicate_urls.append(b.url)
    for field in ("stipend", "duration", "deadline", "eligibility", "location"):
        if getattr(a, field, "not stated") == "not stated" and getattr(b, field) != "not stated":
            setattr(a, field, getattr(b, field))
    return a


def dedupe(postings: list[JobPosting]) -> list[JobPosting]:
    out: list[JobPosting] = []
    for p in postings:
        merged = False
        for i, q in enumerate(out):
            if (_sim(p.company, q.company) >= 0.9
                    and _sim(p.title, q.title) >= 0.85
                    and _loc_compatible(p.location, q.location)):
                out[i] = _merge(q, p)
                merged = True
                break
        if not merged:
            out.append(p)
    return out


def normalise(postings: list[JobPosting]) -> list[JobPosting]:
    for p in postings:
        p.deadline = parse_date(p.deadline)
    return dedupe(postings)