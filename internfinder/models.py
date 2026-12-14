from dataclasses import dataclass, field
from typing import Literal

Mode = Literal["discover", "target_companies", "hybrid"]

NOT_STATED = "not stated"


@dataclass
class Profile:
    mode: Mode = "discover"
    skills: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    degree: str = ""
    graduation_year: int | None = None
    target_companies: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    remote_ok: bool = False
    min_stipend: float | None = None
    resume_text: str = ""

    def validate(self) -> list[str]:
        errors = []
        if not self.roles:
            errors.append("At least one target role is required.")
        if self.mode == "target_companies" and not self.target_companies:
            errors.append("Target-companies mode requires at least one company.")
        if self.mode == "hybrid" and not (self.target_companies or self.skills):
            errors.append("Hybrid mode requires target companies or skills.")
        return errors


@dataclass
class JobPosting:
    title: str
    company: str
    url: str
    source_url: str
    source_type: str  # "official" | "ats" | "job_board" | "unknown"

    location: str = NOT_STATED
    stipend: str = NOT_STATED
    duration: str = NOT_STATED
    deadline: str = NOT_STATED          # ISO date, "rolling", or "not stated"
    eligibility: str = NOT_STATED
    description: str = ""

    skills_required: list[str] = field(default_factory=list)
    skills_preferred: list[str] = field(default_factory=list)

    evidence: dict[str, str] = field(default_factory=dict)  # field -> page line
    duplicate_urls: list[str] = field(default_factory=list)
    status: str = "unverified"          # open | closed | unverified
    status_confidence: float = 0.0

    score: int = 0
    score_breakdown: dict[str, int] = field(default_factory=dict)
    matched_skills: list[str] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    rationale: str = ""
    fetched_at: str = ""