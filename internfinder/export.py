import csv
import io
import json
from datetime import datetime, timezone

from .models import JobPosting

_COLS = ["title", "company", "location", "score", "status", "stipend",
         "duration", "deadline", "eligibility", "matched_skills", "missing_skills",
         "source_type", "url"]


def to_csv(postings: list[JobPosting]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(_COLS)
    for p in postings:
        row = []
        for c in _COLS:
            v = getattr(p, c, "")
            if isinstance(v, list):
                v = "; ".join(v)
            row.append(v)
        w.writerow(row)
    return buf.getvalue()


def to_json(postings: list[JobPosting]) -> str:
    return json.dumps([p.__dict__ for p in postings], indent=2, default=str)


def to_ics(postings: list[JobPosting]) -> str:
    """Deadlines only. Skips 'rolling' and 'not stated' — never invents a date."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Internship Finder//EN",
    ]
    for p in postings:
        if not p.deadline or p.deadline in ("not stated", "rolling"):
            continue
        try:
            dt = datetime.fromisoformat(p.deadline).strftime("%Y%m%d")
        except ValueError:
            continue
        uid = f"{abs(hash((p.url, p.title)))}@internship-finder"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
            f"DTSTART;VALUE=DATE:{dt}",
            f"SUMMARY:Deadline — {p.title} at {p.company}",
            f"DESCRIPTION:Apply by {p.deadline}. {p.url}",
            f"URL:{p.url}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"