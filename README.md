***

# 🎯 Internship Finder
**Live-web internship discovery and matching, powered by TinyFish.**

Built for the TinyFish × GDG Build Day.

## 📖 Overview
Internship Finder is a Streamlit application that searches the live web for internships, extracts key details (stipend, deadline, eligibility, skills), and ranks them against a user's profile using a deterministic scoring engine.

The modern web is hostile to automated scrapers. Instead of crashing or wasting money on bypassing CAPTCHAs, this app uses a **multi-tier resilience strategy** to guarantee results:
1. **ATS JSON APIs (Direct):** It extracts company tokens from search results and hits public Applicant Tracking System APIs (Greenhouse, Lever, Ashby) directly for perfect, high-confidence data.
2. **HTML Fetching:** For standard career pages, it uses TinyFetch to grab the HTML and parses it via embedded JSON-LD or regex.
3. **Snippet Fallback:** If a site blocks the bot (e.g., LinkedIn, Internshala), it falls back to scoring the search snippet and flags the result as "Low Confidence".
4. **Paste Mode:** If a user finds a blocked job they love, they can copy-paste the text into the app to run the extraction engine manually.

## ✨ Core Features
*   **TinyFish Integration:** Uses TinySearch for live discovery and TinyFetch for page scraping.
*   **Credit Guard:** A persistent, client-side hard cap of **$0.50** on paid TinyAgent usage. It uses a ledger file to survive Streamlit reruns and fails closed if the budget is exceeded.
*   **Deterministic Scoring (100 Points):**
    *   **Skills (55 pts):** Matches user skills (and synonyms) against required and preferred job skills.
    *   **Role (15 pts):** Lexical similarity between target roles and job titles.
    *   **Eligibility (15 pts):** Checks graduation year and degree requirements.
    *   **Preferences (15 pts):** Checks location, minimum stipend, and target companies.
*   **Evidence Tracking:** Every extracted field (stipend, deadline) links back to the exact source line in the HTML or JSON.
*   **Exports:** Download results as CSV, JSON, or a `.ics` calendar file for deadlines.
*   **Skill-Gap Summary:** Rolls up missing skills across results to show what you need to learn to unlock more matches.

## 🏗️ Architecture & Data Flow
The pipeline is built in modular stages:
1. **Input (`models.py`):** Validates user profile.
2. **Discovery (`discovery.py`):** Builds TinySearch queries. Extracts company names from job board links to find their official sites.
3. **Extraction (`extraction.py`):** Prioritizes JSON-LD (`JobPosting` schema). Falls back to regex for stipends, dates, and eligibility. Drops full-time roles.
4. **ATS API (`ats.py`):** Bypasses HTML entirely by querying Greenhouse, Lever, and Ashby JSON endpoints.
5. **Normalisation (`normalise.py`):** Parses dates to ISO format (day-first for India) and de-duplicates cross-posted jobs, preferring authoritative links.
6. **Matching (`matching.py`):** Scores jobs and generates a templated rationale.
7. **Verification (`verify.py`):** Re-fetches the top non-ATS results to check if they are still open.
8. **Pipeline (`pipeline.py`):** Orchestrates concurrency, applies a 60-second global run deadline, and manages the fallback flow.

## 🚀 Setup & Installation

### 1. Prerequisites
*   Python 3.10+
*   A TinyFish API Key

### 2. Install Dependencies
```bash
git clone https://github.com/yourusername/Internship-Finder.git
cd Internship-Finder
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Environment Variables
Create a `.env` file in the root directory:
```env
TINYFISH_API_KEY=your_api_key_here
TINYFISH_MOCK=0
```

### 4. Run the App
```bash
streamlit run app.py
```

## 🧪 Testing
The project includes 17 offline unit tests covering date normalisation, de-duplication, budget arithmetic, and extraction logic.
```bash
pytest -q
```

## ⚠️ Limitations & Honesty
As required by the build-day guidelines, here are the explicit limitations of this application:
*   **Bot Protection:** Major job boards (LinkedIn, Internshala, Glassdoor) actively block automated fetches. We do not bypass logins or CAPTCHAs. Results from these sites are scored via **Search Snippets only** and are clearly labeled "Low Confidence" in the UI.
*   **Credit Guard:** The $0.50 cap is enforced client-side by this app. It cannot stop spend from other processes using the same key. The Agent fallback is intentionally disabled by default to guarantee a $0.00 spend during live demos.
*   **Extraction Rules:** Extraction relies on JSON-LD or regex. Highly unstructured HTML may result in missing fields (displayed as "not stated") rather than hallucinated data.
*   **Role Similarity:** Role matching uses lexical (token overlap) similarity, not deep semantic AI. 

## 🛠️ Built With
*   [Streamlit](https://streamlit.io/)
*   [TinyFish](https://tinyfish.ai/) (Search, Fetch, Agent)
*   [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
*   [httpx](https://www.python-httpx.org/)
*   [python-dateutil](https://dateutil.readthedocs.io/en/stable/)
