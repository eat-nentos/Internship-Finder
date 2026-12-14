# Internship Finder (TinyFish Build Day)

## What it does
Searches the live web for internships, extracts details, and scores them against a user profile. 

## Architecture
- **Discovery:** TinySearch API.
- **Extraction:** A dual-engine approach. 
  1. **ATS APIs:** We parse job URLs to detect Applicant Tracking Systems (Greenhouse, Lever, Ashby). We query their public JSON APIs directly for perfect, high-confidence data.
  2. **HTML Fetching:** For standard pages, we use TinyFetch to grab HTML and parse it via JSON-LD and regex.
- **Matching:** Deterministic scoring (Skills 55, Role 15, Eligibility 15, Preferences 15).
- **Credit Guard:** A persistent, client-side hard cap of $0.50 on Agent usage (saved to a JSON ledger).

## Why we skip certain links
Live testing proved that many major job boards (LinkedIn, Internshala) aggressively block bot fetches. Instead of failing or spending money on the paid Agent, we gracefully fall back to parsing the **Search Snippet**. These are marked "Low Confidence" in the UI.

## How to Run
1. `pip install -r requirements.txt`
2. Add `TINYFISH_API_KEY` to `.env`
3. `streamlit run app.py`

## Credits & Limitations
* The Agent is disabled by default to guarantee $0.00 spend.
* Skill matching uses a 150-word built-in vocabulary, extended dynamically by the user's profile input.
* Several job boards are unfetchable. A "Coverage Line" in the UI honestly reports exactly how many jobs were fetched vs snippet-only.