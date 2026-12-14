import os
from dotenv import load_dotenv
load_dotenv()

from internfinder.config import Config
from internfinder.models import Profile
from internfinder.pipeline import run

print("Starting pipeline...")
profile = Profile(
    mode="discover",
    roles=["Software Engineer Intern", "Backend Intern"],
    skills=["Python", "Java"],
    degree="B.Tech",
    graduation_year=2027,
    target_companies=[],
    locations=["India", "Remote"],
    remote_ok=True
)

config = Config.from_env()
config.mock = False # Force live mode

print("Running search and fetch. This might take a minute...")
try:
    result = run(profile, config)
    print("\n--- FINISHED ---")
    print(f"Found {len(result.postings)} postings.\n")
    
    # PRINT THE ACTUAL JOBS
    for i, p in enumerate(result.postings, 1):
        print(f"{i}. [{p.score}/100] {p.title} at {p.company}")
        print(f"   Location: {p.location} | Status: {p.status} | Source: {p.source_type}")
        print(f"   URL: {p.url}\n")

    print(f"Failures: {len(result.failures)}")
    for f in result.failures:
        print(f" - {f}")
    print(f"Usage: {result.usage}")
    print(f"Guard: {result.guard}")
except Exception as e:
    print(f"\nCRASHED: {e}")