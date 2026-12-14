import os
from dotenv import load_dotenv
load_dotenv()

from internfinder.config import Config
from internfinder.budget import CreditGuard
from internfinder.tinyfish import TinyFishClient

config = Config.from_env()
config.mock = False
guard = CreditGuard()
client = TinyFishClient(config, guard)

print("1. Testing Search API...")
try:
    res = client.search("python internship bangalore", limit=2)
    print("Search Success! Got", len(res), "results.")
    print("First result:", res[0]["url"] if res else "None")
except Exception as e:
    print("Search Failed:", e)

print("\n2. Testing Fetch API...")
try:
    # Testing a real URL from your previous screenshot
    test_url = "https://internshala.com/internships/work-from-home-software-development-internships/"
    print(f"Fetching {test_url}...")
    res = client.fetch([test_url])
    print("Fetch Success! Returned data length:", len(res[0].get("html", "")) if res else 0)
except Exception as e:
    print("Fetch Failed:", e)