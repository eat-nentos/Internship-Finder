from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from .budget import CreditGuard
from .config import Config
from .discovery import build_queries, collect_candidates
from .extraction import extract
from .matching import rank, skill_gap_summary
from .models import JobPosting, Profile
from .normalise import normalise
from .tinyfish import TinyFishClient
from .verify import verify_top


@dataclass
class RunResult:
    postings: list[JobPosting] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    guard: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    skill_gap: list = field(default_factory=list)


def run(profile: Profile, config: Config | None = None) -> RunResult:
    config = (config or Config.from_env()).validate()
    guard = CreditGuard(
        max_usd=config.max_credit_usd,
        cost_per_step_usd=config.cost_per_step_usd,
        steps_per_run=config.agent_steps_per_run,
        margin=config.agent_step_margin,
    )
    client = TinyFishClient(config, guard)
    result = RunResult()

    # 1-2. Discovery
    queries = build_queries(profile)
    raw_results: list[dict] = []
    for q in queries:
        try:
            raw_results.extend(client.search(q, limit=10))
        except Exception as e:
            result.failures.append(f"search '{q}' failed: {e}")

    candidates = collect_candidates(raw_results, profile, cap=config.max_candidates)
    if not candidates:
        result.failures.append("no candidate URLs discovered")
        result.usage = dict(client.usage)
        result.guard = guard.snapshot()
        return result

     # 3-4. Fetch in bounded parallel
    pages: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=config.max_concurrent_fetches) as pool:
        futures = {pool.submit(client.fetch, [c["url"]]): c for c in candidates}
        for fut in as_completed(futures, timeout=config.per_source_timeout_s * 2):
            c = futures[fut]
            try:
                for page in fut.result():
                    page["source_type"] = c["source_type"]
                    pages[c["url"]] = page
            except Exception as e:
                result.failures.append(f"fetch {c['url']} failed: {e}")

    # Agent fallback (ONLY on EMPTY outcome)
    for c in candidates:
        page = pages.get(c["url"])
        if not page or page.get("outcome") != "EMPTY":
            continue
            
        print(f"[*] Trying Agent fallback for: {c['url']}")
        agent = client.run_agent(c["url"], "Return the full job posting HTML for this page.")
        if agent.ok:
            pages[c["url"]] = {
                "url": c["url"], "html": str(agent.output or ""),
                "markdown": "", "ok": True, "outcome": "OK", "source_type": c["source_type"]
            }

    # 5. Extraction & Snippet Fallback
    postings: list[JobPosting] = []
    for c in candidates:
        page = pages.get(c["url"])
        
        # If Fetch was successful, extract normally
        if page and page.get("outcome") == "OK":
            try:
                p = extract(page)
                if p:
                    postings.append(p)
            except Exception as e:
                result.failures.append(f"extract {c['url']}: {e}")
                
        # If DEAD, log and skip completely
        elif page and page.get("outcome") == "DEAD":
            result.failures.append(f"dead link: {c['url']}")
            
        # If BLOCKED or EMPTY, use Snippet Fallback
        else:
            outcome = page.get("outcome") if page else "UNKNOWN"
            result.failures.append(f"snippet-only ({outcome}): {c['url']}")
            
            # Create a low-confidence posting from the search snippet
            snippet = c.get("snippet", "")
            postings.append(JobPosting(
                title=c.get("title", "Unknown Role"),
                company="Unknown (See link)",
                url=c["url"],
                source_url=c["url"],
                source_type=c["source_type"],
                description=snippet,
                status="unverified",
                status_confidence=0.0,
                evidence={"snippet": snippet[:100] + "..."}
            ))
    # 6-7. Normalise, rank, verify
    postings = normalise(postings)
    postings = rank(postings, profile)
    postings = verify_top(postings, client, top_n=config.verify_top_n)

    result.postings = postings
    result.skill_gap = skill_gap_summary(postings)
    result.usage = dict(client.usage)
    result.guard = guard.snapshot()
    counts: dict[str, int] = {}
    for p in postings:
        counts[p.source_type] = counts.get(p.source_type, 0) + 1
    result.coverage = counts
    return result