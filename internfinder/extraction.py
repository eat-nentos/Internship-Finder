import json
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from .models import NOT_STATED, JobPosting
from .skills import find_skills

_INTERN_WORDS = ("intern", "trainee", "apprentice", "summer analyst", "co-op", "coop")
_FULLTIME_WORDS = ("senior", "staff", "principal", "lead ", "manager", "director")

_STIPEND_RE = re.compile(r"(?:stipend|salary|pay|compensation)\s*[:\-]?\s*((?:₹|rs\.?|inr|\$)?\s*[\d,]+(?:\s*(?:k|per month|/month|per annum|/year))?)", re.I)
_DURATION_RE = re.compile(r"(?:duration|period|tenure)\s*[:\-]?\s*([\w\s\-]+?(?:month|months|week|weeks|year|years))", re.I)
_DEADLINE_RE = re.compile(r"(?:apply by|deadline|last date(?: to apply)?|applications? close)\s*[:\-]?\s*([\w\s,\-/]+\d{4})", re.I)
_ELIGIBILITY_RE = re.compile(r"(?:eligibility|qualifications?|who can apply|requirements?)\s*[:\-]\s*(.+)", re.I)
_CLOSED_RE = re.compile(r"no longer accepting|position (?:has been )?filled|applications? (?:are )?closed|this (?:job|position) is closed", re.I)


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def _text(html: str) -> str:
    soup = _soup(html)
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return re.sub(r"\n{2,}", "\n", soup.get_text("\n")).strip()


def _jsonld(html: str) -> dict | None:
    soup = _soup(html)
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for c in candidates:
            if isinstance(c, dict) and c.get("@type") == "JobPosting":
                return c
    return None


def _line_with(text: str, pattern: re.Pattern) -> str:
    for line in text.split("\n"):
        if pattern.search(line):
            return line.strip()
    return ""


def _first(pattern: re.Pattern, text: str, group: int = 1) -> str:
    m = pattern.search(text)
    return m.group(group).strip() if m else ""


def _is_internship(title: str, text: str) -> bool:
    t = (title or "").lower()
    if any(w in t for w in _INTERN_WORDS):
        return True
    if any(w in t for w in _FULLTIME_WORDS):
        return False
    return any(w in text.lower()[:500] for w in _INTERN_WORDS)


def extract(page: dict) -> JobPosting | None:
    if not page.get("ok") or page.get("blocked"):
        return None
    html = page.get("html") or ""
    if not html and page.get("markdown"):
        html = page["markdown"]
    text = _text(html)
    ld = _jsonld(html) or {}

    title = (ld.get("title") or _first(re.compile(r"^#?\s*(.+)$", re.M), text) or "").strip()
    company = ((ld.get("hiringOrganization") or {}).get("name")
               or _first(re.compile(r"Company\s*[:\-]\s*(.+)", re.I), text)
               or NOT_STATED)
    loc = (((ld.get("jobLocation") or {}).get("address") or {}).get("addressLocality")
           or _first(re.compile(r"Location\s*[:\-]\s*(.+)", re.I), text)
           or NOT_STATED)

    if not title or not _is_internship(title, text):
        return None

    evidence = {}
    stipend = _first(_STIPEND_RE, text)
    if stipend:
        evidence["stipend"] = _line_with(text, _STIPEND_RE)
    duration = _first(_DURATION_RE, text)
    if duration:
        evidence["duration"] = _line_with(text, _DURATION_RE)
    deadline = ld.get("validThrough") or _first(_DEADLINE_RE, text)
    if deadline:
        evidence["deadline"] = _line_with(text, _DEADLINE_RE) or str(deadline)
    eligibility = _first(_ELIGIBILITY_RE, text)
    if eligibility:
        evidence["eligibility"] = _line_with(text, _ELIGIBILITY_RE)

    body = (ld.get("description") or "") + "\n" + text
    required = find_skills(body)
    # crude: split required/preferred by nearby "good to have" / "preferred" section
    pref_section = ""
    m = re.search(r"(?:good to have|preferred|bonus|nice to have)\s*[:\-]\s*(.+)", body, re.I)
    if m:
        pref_section = m.group(1)
    preferred = find_skills(pref_section) if pref_section else set()
    required = required - preferred

    status = "open"
    if _CLOSED_RE.search(text):
        status = "closed"

    url = page["url"]
    return JobPosting(
        title=title,
        company=company,
        url=url,
        source_url=url,
        source_type=page.get("source_type", "unknown"),
        location=loc,
        stipend=stipend or NOT_STATED,
        duration=duration or NOT_STATED,
        deadline=str(deadline) if deadline else NOT_STATED,
        eligibility=eligibility or NOT_STATED,
        description=text[:2000],
        skills_required=sorted(required),
        skills_preferred=sorted(preferred),
        evidence=evidence,
        status=status,
        status_confidence=1.0 if status == "closed" else 0.6,
        fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )