import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field

from .budget import CreditGuard
from .config import Config
from .discovery import build_queries, collect_candidates, classify
from .extraction import extract
from .matching import rank, skill_gap_summary
from .models import JobPosting, Profile
from .normalise import normalise
from .tinyfish import TinyFishClient
from .verify import verify_top

# Import the ATS and Seed modules
from .ats import parse_ats_url, fetch_ats_board
from .seed_boards import SEED_BOARDS

@dataclass
class RunResult:
    postings: list[JobPosting] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    guard: dict = field(default_factory=dict)
    coverage: dict = field(default_factory=dict)
    skill_gap: list = field(default_factory=list)


def run(profile: Profile, config: Config | None = None) -> RunResult:
    start_time = time.time() # Global Deadline Timer Start
    config = (config or Config.from_env()).validate()
    
    guard = CreditGuard(
        max_usd=config.max_credit_usd,
        cost_per_step_usd=config.cost_per_step_usd,
        steps_per_run=config.agent_steps_per_run,
        margin=config.agent_step_margin,
    )
    client = TinyFishClient(config, guard)
    result = RunResult()

    # 1-2. Discovery (Live Search)
    queries = build_queries(profile)
    raw_results: list[dict] = []
    for q in queries:
        if time.time() - start_time > 60:
            result.failures.append("Global 60s deadline reached during search.")
            break
        try:
            raw_results.extend(client.search(q, limit=10))
        except Exception as e:
            result.failures.append(f"search '{q}' failed: {e}")

    candidates, company_queries = collect_candidates(raw_results, profile, cap=config.max_candidates)

    # 3. ATS Direct API Fetching
    ats_postings = []
    seen_boards = set()
    
    # A. Fetch from the guaranteed Seed List first
    for provider, token in SEED_BOARDS:
        if time.time() - start_time > 60:
            break
        board_key = f"{provider}:{token}"
        if board_key not in seen_boards:
            seen_boards.add(board_key)
            print(f"[*] Fetching Seed ATS Board: {board_key}...")
            ats_postings.extend(fetch_ats_board(provider, token))
            
    # B. Fetch any ATS links found in the live search
    for c in candidates:
        if time.time() - start_time > 60:
            break
        ats_info = parse_ats_url(c["url"])
        if ats_info:
            provider, token = ats_info
            board_key = f"{provider}:{token}"
            if board_key not in seen_boards:
                seen_boards.add(board_key)
                print(f"[*] Found Live ATS Link! Fetching API: {board_key}...")
                ats_postings.extend(fetch_ats_board(provider, token))

    if not candidates and not ats_postings:
        result.failures.append("no candidate URLs or ATS boards discovered")
        result.usage = dict(client.usage)
        result.guard = guard.snapshot()
        return result

    # 4. Fetch standard HTML pages (in parallel)
    pages: dict[str, dict] = {}
    if candidates and (time.time() - start_time) < 60:
        with ThreadPoolExecutor(max_workers=config.max_concurrent_fetches) as pool:
            futures = {pool.submit(client.fetch, [c["url"]]): c for c in candidates}
            try:
                for fut in as_completed(futures, timeout=config.per_source_timeout_s * 2):
                    c = futures[fut]
                    try:
                        for page in fut.result():
                            page["source_type"] = c["source_type"]
                            pages[c["url"]] = page
                    except Exception as e:
                        result.failures.append(f"fetch {c['url']} failed: {e}")
            except Exception:
                result.failures.append("Global fetch timeout reached.")

    # NOTE: Agent fallback is intentionally skipped for the demo to guarantee $0.00 spend.

    # 5. Extraction & Snippet Fallback
    postings: list[JobPosting] = []
    
    # Add all the perfect JSON API jobs
    postings.extend(ats_postings)
    
    # Process the scraped HTML or snippets
    for c in candidates:
        page = pages.get(c["url"])
        
        if page and page.get("outcome") == "OK":
            try:
                p = extract(page)
                if p:
                    postings.append(p)
            except Exception as e:
                result.failures.append(f"extract {c['url']}: {e}")
                
        elif page and page.get("outcome") == "DEAD":
            result.failures.append(f"dead link: {c['url']}")
            
        else:
            # Snippet Fallback
            outcome = page.get("outcome") if page else "UNKNOWN"
            result.failures.append(f"snippet-only ({outcome}): {c['url']}")
            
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

    if not postings:
        result.failures.append("no internship postings extracted")
        result.usage = dict(client.usage)
        result.guard = guard.snapshot()
        return result

    # 6-7. Normalise, rank, verify
    postings = normalise(postings)
    postings = rank(postings, profile)
    
    # Verify top non-ATS pages (we don't need to verify API pages)
    if (time.time() - start_time) < 60:
        verify_targets = [p for p in postings if p.source_type != "ats_api"][:config.verify_top_n]
        if verify_targets:
            try:
                verify_top(verify_targets, client, top_n=len(verify_targets))
            except Exception as e:
                result.failures.append(f"verification failed: {e}")

    # Package the results
    result.postings = postings
    result.skill_gap = skill_gap_summary(postings)
    result.usage = dict(client.usage)
    result.guard = guard.snapshot()
    
    counts: dict[str, int] = {}
    for p in postings:
        counts[p.source_type] = counts.get(p.source_type, 0) + 1
    result.coverage = counts
    
    print(f"[*] Pipeline finished in {time.time() - start_time:.1f} seconds.")
    return result