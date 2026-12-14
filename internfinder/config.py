import os
from dataclasses import dataclass, field


def _env(key, default, cast=str):
    v = os.environ.get(key, "")
    if v == "":
        return default
    try:
        return cast(v)
    except (TypeError, ValueError):
        return default


@dataclass
class Config:
    api_key: str = ""
    mock: bool = False

    search_url: str = "https://api.search.tinyfish.ai"
    fetch_url: str = "https://api.fetch.tinyfish.ai"
    agent_url: str = "https://agent.tinyfish.ai/v1/automation/run-async"
    runs_url: str = "https://agent.tinyfish.ai/v1/runs"

    max_credit_usd: float = 0.50
    cost_per_step_usd: float = 0.016
    agent_steps_per_run: int = 8
    agent_step_margin: int = 2
    agent_timeout_s: float = 45.0

    max_candidates: int = 25
    max_concurrent_fetches: int = 5
    per_source_timeout_s: float = 20.0
    verify_top_n: int = 10

    @classmethod
    def from_env(cls):
        return cls(
            api_key=_env("TINYFISH_API_KEY", ""),
            mock=_env("TINYFISH_MOCK", "0") in ("1", "true", "True"),
            max_credit_usd=_env("MAX_CREDIT_USD", 0.50, float),
            cost_per_step_usd=_env("COST_PER_STEP_USD", 0.016, float),
            agent_steps_per_run=_env("AGENT_STEPS_PER_RUN", 8, int),
            agent_step_margin=_env("AGENT_STEP_MARGIN", 2, int),
            agent_timeout_s=_env("AGENT_TIMEOUT_S", 45.0, float),
            max_candidates=_env("MAX_CANDIDATES", 25, int),
            max_concurrent_fetches=_env("MAX_CONCURRENT_FETCHES", 5, int),
            per_source_timeout_s=_env("PER_SOURCE_TIMEOUT_S", 20.0, float),
        )

    def validate(self):
        if not self.mock and not self.api_key:
            raise ValueError(
                "TINYFISH_API_KEY is not set. Set it in .env, or set TINYFISH_MOCK=1 "
                "to run offline with fixture data."
            )
        return self