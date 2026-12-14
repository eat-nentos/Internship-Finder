import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from .budget import CreditGuard
from .config import Config


@dataclass
class AgentResult:
    ok: bool
    output: Any = None
    steps: int = 0
    reason: str = ""


def _pick(d: dict, *keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


_BLOCK_WORDS = (
    "captcha", "are you a robot", "verify you are human",
    "sign in to continue", "log in to view", "login required",
    "access denied", "you have been blocked",
)


def _looks_blocked(text: str) -> bool:
    t = (text or "").lower()
    return any(w in t for w in _BLOCK_WORDS)


class TinyFishClient:
    def __init__(self, config: Config, guard: CreditGuard):
        self.config = config
        self.guard = guard
        self._client = httpx.Client(timeout=30.0)
        self.usage = {"searches": 0, "fetches": 0, "agent_runs": 0}

    # --- Search ---------------------------------------------------------
    def search(self, query: str, limit: int = 10) -> list[dict]:
        self.usage["searches"] += 1
        if self.config.mock:
            return _mock_search(query, limit)
        r = self._client.get(
            self.config.search_url,
            params={"query": query},
            headers={"X-API-Key": self.config.api_key},
        )
        r.raise_for_status()
        data = r.json()
        items = _pick(data, "results", "data", "organic", "items", default=[]) or []
        out = []
        for it in items[:limit]:
            out.append({
                "url": _pick(it, "url", "link", "href", default="") or "",
                "title": _pick(it, "title", "name", default="") or "",
                "snippet": _pick(it, "snippet", "description", "content", default="") or "",
            })
        return [x for x in out if x["url"]]

    # --- Fetch ----------------------------------------------------------
    def fetch(self, urls: list[str]) -> list[dict]:
        self.usage["fetches"] += 1
        if self.config.mock:
            return _mock_fetch(urls)
        
        try:
            r = self._client.post(
                self.config.fetch_url,
                json={"urls": urls},
                headers={"X-API-Key": self.config.api_key},
            )
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return [{"url": u, "outcome": "SERVER_ERROR", "error": str(e), "ok": False} for u in urls]

        items = _pick(data, "pages", "results", "data", "documents", default=[]) or []
        
        # If TinyFish returns an error at the root level, map it to the URLs
        if not items and isinstance(data, dict) and data.get("error"):
            return [{"url": u, "outcome": "BLOCKED", "error": data.get("error"), "ok": False} for u in urls]

        out = []
        for i, it in enumerate(items):
            # Fallback to the requested URL if the API doesn't echo it back
            url = _pick(it, "url", "requested_url", default="") or (urls[i] if i < len(urls) else "")
            
            status = _pick(it, "status", default=200)
            error = _pick(it, "error", default="")
            html = _pick(it, "html", default="") or ""
            md = _pick(it, "markdown", "text", "content", default="") or ""
            
            text = md or html
            
            # Classify the outcome
            if status in (404, 410) or "not_found" in str(error):
                outcome = "DEAD"
            elif status in (403, 429) or _looks_blocked(text):
                outcome = "BLOCKED"
            elif status >= 500:
                outcome = "SERVER_ERROR"
            elif not text.strip():
                outcome = "EMPTY"
            else:
                outcome = "OK"
                
            out.append({
                "url": url,
                "markdown": md,
                "html": html,
                "ok": outcome == "OK",
                "outcome": outcome,
                "status_code": status,
                "error": error,
            })
        return out
    # --- Agent (budget-guarded) ----------------------------------------
    def run_agent(self, url: str, goal: str) -> AgentResult:
        if not self.guard.reserve():
            return AgentResult(ok=False, reason="credit cap reached — agent run refused")
        self.usage["agent_runs"] += 1
        try:
            if self.config.mock:
                time.sleep(0.05)
                self.guard.settle(self.config.agent_steps_per_run)
                return AgentResult(ok=True, output="", steps=self.config.agent_steps_per_run)
            r = self._client.post(
                self.config.agent_url,
                json={"url": url, "goal": goal},
                headers={"X-API-Key": self.config.api_key},
            )
            r.raise_for_status()
            run_id = _pick(r.json(), "run_id", "id", "runId")
            if not run_id:
                self.guard.release()
                return AgentResult(ok=False, reason="no run_id in response")
            return self._poll(run_id)
        except Exception as e:
            self.guard.release()
            return AgentResult(ok=False, reason=f"agent start failed: {e}")

    def _poll(self, run_id: str) -> AgentResult:
        deadline = time.monotonic() + self.config.agent_timeout_s
        allowance = self.config.agent_steps_per_run + self.config.agent_step_margin
        last_steps = 0
        while time.monotonic() < deadline:
            time.sleep(1.0)
            try:
                r = self._client.get(
                    f"{self.config.runs_url}/{run_id}",
                    headers={"X-API-Key": self.config.api_key},
                )
                data = r.json()
            except Exception:
                continue
            status = str(_pick(data, "status", "state", default="")).lower()
            steps = _pick(data, "steps", "step_count", "num_steps", "credits_used")
            if isinstance(steps, int):
                last_steps = steps
                if steps >= allowance:
                    self._cancel(run_id)
                    self.guard.settle(steps)
                    return AgentResult(ok=False, reason="step allowance reached", steps=steps)
            if status in ("succeeded", "success", "completed", "done", "finished"):
                self.guard.settle(last_steps or None)
                return AgentResult(ok=True, output=_pick(data, "output", "result"), steps=last_steps)
            if status in ("failed", "error", "cancelled", "canceled"):
                self.guard.settle(last_steps or None)
                return AgentResult(ok=False, reason=status, steps=last_steps)
        self._cancel(run_id)
        self.guard.settle(last_steps or None)
        return AgentResult(ok=False, reason="agent timeout", steps=last_steps)

    def _cancel(self, run_id: str) -> None:
        try:
            self._client.post(
                f"{self.config.runs_url}/{run_id}/cancel",
                headers={"X-API-Key": self.config.api_key},
            )
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Mock fixtures — deterministic, no network. Used when TINYFISH_MOCK=1.
# ---------------------------------------------------------------------------

_JSONLD = '<script type="application/ld+json">{}</script>'

_MOCK_PAGES = {
    "https://boards.greenhouse.io/acme/jobs/1001": (
        "Python Backend Intern at Acme",
        _JSONLD.format(json.dumps({
            "@type": "JobPosting",
            "title": "Python Backend Intern",
            "hiringOrganization": {"name": "Acme"},
            "jobLocation": {"address": {"addressLocality": "Bengaluru, India"}},
            "validThrough": "2027-01-31",
            "employmentType": "INTERN",
            "description": "Build REST APIs in Python with Django. Docker, PostgreSQL, Git required. Stipend: ₹40,000 per month. Duration: 6 months. Eligibility: B.Tech CSE, batch 2027.",
        }))
    ),
    "https://jobs.lever.co/beta/1002": (
        "Data Science Intern at Beta",
        _JSONLD.format(json.dumps({
            "@type": "JobPosting",
            "title": "Data Science Intern",
            "hiringOrganization": {"name": "Beta Corp"},
            "jobLocation": {"address": {"addressLocality": "Remote"}},
            "validThrough": "2027-02-15",
            "employmentType": "INTERN",
            "description": "Work on machine learning models with Python, pandas, scikit-learn, PyTorch. Stipend: ₹35,000/month. Duration: 3 months. Open to batch 2026 and 2027.",
        }))
    ),
    "https://gamma.example.com/careers/swe-intern": (
        "Software Engineering Intern at Gamma",
        "<h1>Software Engineering Intern</h1>"
        "<p>Company: Gamma</p>"
        "<p>Location: Hyderabad, India</p>"
        "<p>Apply by: 20 Jan 2027</p>"
        "<p>Eligibility: B.Tech/BE, batch 2027. CS/IT branches preferred.</p>"
        "<p>Stipend: Rs. 25,000 per month</p>"
        "<p>Duration: 4 months</p>"
        "<p>Skills: Java, Spring, MySQL, REST APIs. Good to have: React, Docker.</p>",
    ),
    "https://www.linkedin.com/jobs/view/2003": (
        "Data Science Intern (Remote) — Beta Corp",
        "<p>Data Science Intern</p><p>Beta Corp</p><p>Remote</p>"
        "<p>We are hiring interns for ML. Python, PyTorch, pandas required.</p>"
        "<p>Stipend: ₹35,000 per month. Apply by: 15 Feb 2027.</p>",
    ),
    "https://delta.example.com/jobs/ml-intern": (
        "ML Intern at Delta (closed)",
        "<h1>ML Intern</h1><p>Delta Labs</p><p>Bengaluru</p>"
        "<p>This position is no longer accepting applications.</p>"
        "<p>Python, TensorFlow, machine learning.</p>",
    ),
    "https://eps.example.com/careers/senior-swe": (
        "Senior Software Engineer at Epsilon",
        _JSONLD.format(json.dumps({
            "@type": "JobPosting",
            "title": "Senior Software Engineer",
            "hiringOrganization": {"name": "Epsilon"},
            "jobLocation": {"address": {"addressLocality": "Pune"}},
            "employmentType": "FULL_TIME",
            "description": "5+ years Python, AWS, Kubernetes, distributed systems.",
        }))
    ),
}

_MOCK_INDEX = [
    ("https://boards.greenhouse.io/acme/jobs/1001", "Python Backend Intern at Acme", "Internship, Bengaluru"),
    ("https://jobs.lever.co/beta/1002", "Data Science Intern at Beta", "Internship, Remote"),
    ("https://gamma.example.com/careers/swe-intern", "Software Engineering Intern at Gamma", "Internship, Hyderabad"),
    ("https://www.linkedin.com/jobs/view/2003", "Data Science Intern — Beta Corp", "Internship, Remote"),
    ("https://delta.example.com/jobs/ml-intern", "ML Intern at Delta", "Internship, Bengaluru"),
    ("https://eps.example.com/careers/senior-swe", "Senior Software Engineer at Epsilon", "Full time, Pune"),
]


def _mock_search(query: str, limit: int) -> list[dict]:
    q = query.lower()
    out = []
    for url, title, snippet in _MOCK_INDEX:
        if any(tok in (title + " " + snippet).lower() for tok in q.split() if len(tok) > 2):
            out.append({"url": url, "title": title, "snippet": snippet})
    if not out:  # ensure non-empty so the pipeline always has something to chew on
        out = [{"url": u, "title": t, "snippet": s} for u, t, s in _MOCK_INDEX[:3]]
    return out[:limit]


def _mock_fetch(urls: list[str]) -> list[dict]:
    out = []
    for u in urls:
        entry = _MOCK_PAGES.get(u)
        if not entry:
            out.append({"url": u, "markdown": "", "html": "", "ok": False, "blocked": False})
            continue
        title, html = entry
        text = f"<h1>{title}</h1>\n{html}"
        out.append({"url": u, "markdown": "", "html": text, "ok": True, "blocked": False})
    return out