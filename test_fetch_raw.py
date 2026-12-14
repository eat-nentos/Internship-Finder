import httpx, os, json
from dotenv import load_dotenv

load_dotenv()

url = "https://internshala.com/internship/detail/python-development-internship-in-bangalore-at-aiviio179069410"
api_key = os.environ["TINYFISH_API_KEY"]

r = httpx.post(
    "https://api.fetch.tinyfish.ai",
    json={"urls": [url]},
    headers={"X-API-Key": api_key},
    timeout=20.0
)

print("Status:", r.status_code)
print(json.dumps(r.json(), indent=2))