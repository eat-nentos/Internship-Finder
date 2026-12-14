import os

import streamlit as st
from dotenv import load_dotenv

from internfinder.config import Config
from internfinder.export import to_csv, to_ics, to_json
from internfinder.models import Profile
from internfinder.pipeline import run

load_dotenv()
st.set_page_config(page_title="Internship Finder", page_icon="🎯", layout="wide")
st.title("Internship Finder")
st.caption("Live-web internship discovery powered by TinyFish. Scores are heuristic, not ground truth.")

# --- Sidebar: profile -------------------------------------------------------
with st.sidebar:
    st.header("Your profile")
    mode = st.selectbox("Mode", ["discover", "target_companies", "hybrid", "paste_mode"])
    roles = st.text_input("Target roles (comma-separated)", "Backend Engineer, Data Science Intern")
    skills = st.text_input("Skills (comma-separated)", "Python, SQL, Docker")
    degree = st.text_input("Degree", "B.Tech")
    grad_year = st.number_input("Graduation year", min_value=2024, max_value=2035, value=2027)
    targets = st.text_input("Target companies (optional, comma-separated)", "")
    locations = st.text_input("Locations (comma-separated)", "Bengaluru, Hyderabad, Remote")
    remote = st.checkbox("Remote OK", value=True)
    min_stipend = st.number_input("Minimum stipend (₹/month, 0 = any)", min_value=0, value=0)
    run_btn = st.button("🔍 Find internships", type="primary", use_container_width=True)
    st.divider()
    mock = st.toggle("Mock mode (no API key)", value=os.environ.get("TINYFISH_MOCK") == "1")
    if mock:
        os.environ["TINYFISH_MOCK"] = "1"
    else:
        os.environ.pop("TINYFISH_MOCK", None)

# --- Run --------------------------------------------------------------------
if run_btn:
    profile = Profile(
        mode=mode,
        roles=[r.strip() for r in roles.split(",") if r.strip()],
        skills=[s.strip() for s in skills.split(",") if s.strip()],
        degree=degree.strip(),
        graduation_year=int(grad_year),
        target_companies=[c.strip() for c in targets.split(",") if c.strip()],
        locations=[l.strip() for l in locations.split(",") if l.strip()],
        remote_ok=remote,
        min_stipend=int(min_stipend) or None,
    )
    errs = profile.validate()
    if errs:
        for e in errs:
            st.error(e)
    else:
        if mode == "paste_mode":
            # NEW: Paste Mode Logic
            pasted_html = st.session_state.get("pasted_html", "")
            if not pasted_html:
                st.error("Please paste the job description HTML/Text in the main window first.")
            else:
                with st.spinner("Parsing pasted text..."):
                    from internfinder.extraction import extract
                    from internfinder.normalise import normalise
                    from internfinder.matching import rank
                    from internfinder.pipeline import RunResult
                    from internfinder.budget import CreditGuard
                    
                    page = {"url": "pasted_text", "html": pasted_html, "ok": True, "blocked": False, "source_type": "official"}
                    p = extract(page)
                    
                    if p:
                        postings = rank(normalise([p]), profile)
                        res = RunResult(postings=postings)
                        res.guard = CreditGuard().snapshot()
                        res.usage = {"searches": 0, "fetches": 1, "agent_runs": 0}
                        res.coverage = {"official": 1}
                        st.session_state["result"] = res
                        st.success("Successfully extracted and scored pasted job!")
                    else:
                        st.error("Could not extract an internship from the pasted text. Make sure the title contains 'Intern'.")
        else:
            # NORMAL LIVE SEARCH
            with st.spinner("Searching, fetching, extracting, ranking…"):
                try:
                    result = run(profile, Config.from_env().validate())
                    st.session_state["result"] = result
                except Exception as e:
                    st.exception(e)
# --- Render -----------------------------------------------------------------
result = st.session_state.get("result")
if result:
    g = result.guard
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Results", len(result.postings))
    c2.metric("Searches", result.usage.get("searches", 0))
    c3.metric("Agent steps", g["spent_steps"])
    c4.metric("Est. spend", f"${g['estimated_spend_usd']:.3f}", help=f"Cap ${g['max_usd']:.2f}")

    st.subheader("Filters")
    f1, f2, f3 = st.columns(3)
    min_score = f1.slider("Minimum score", 0, 100, 0)
    status_filter = f2.multiselect("Status", ["open", "closed", "unverified"],
                                   default=["open", "unverified"])
    type_filter = f3.multiselect("Source", list(result.coverage.keys()) or ["official", "ats", "job_board"],
                                 default=list(result.coverage.keys()))

    shown = [p for p in result.postings
             if p.score >= min_score and p.status in status_filter and p.source_type in type_filter]

    if result.failures:
        with st.expander(f"⚠️ {len(result.failures)} source(s) failed or were skipped"):
            for f in result.failures:
                st.write("•", f)

    if result.skill_gap:
        with st.expander("📈 Skill-gap summary — what would unlock more matches"):
            for skill, count in result.skill_gap[:10]:
                st.write(f"**{skill}** → would unlock {count} more posting(s)")

    for p in shown:
        header = f"{p.score}/100 — {p.title} · {p.company} · {p.location}"
        with st.expander(header):
            a, b, c = st.columns(3)
            a.write(f"**Status:** {p.status}")
            b.write(f"**Source:** {p.source_type}")
            c.write(f"**Deadline:** {p.deadline}")
            if "snippet" in p.evidence:
                st.warning("⚠️ **Low confidence:** This site blocked automated fetching. The details below are from the search snippet. Click the link to view the live role.")

            st.markdown(f"**Score breakdown:** " +
                        " · ".join(f"{k}={v}" for k, v in p.score_breakdown.items()))
            st.write("**Rationale:**", p.rationale)
            if p.matched_skills:
                st.write("✅ Matched:", ", ".join(p.matched_skills))
            if p.missing_skills:
                st.write("❌ Missing:", ", ".join(p.missing_skills))

            st.markdown("**Fields & evidence**")
            for field in ("stipend", "duration", "deadline", "eligibility", "location"):
                val = getattr(p, field)
                ev = p.evidence.get(field, "")
                st.write(f"- **{field}**: {val}" + (f"  \n  *source line:* `{ev}`" if ev else ""))

            st.markdown(f"[Open posting]({p.url})")
            if p.duplicate_urls:
                st.caption("Also found at: " + ", ".join(p.duplicate_urls))

    st.divider()
    st.subheader("Export")
    d1, d2, d3 = st.columns(3)
    d1.download_button("⬇️ CSV", to_csv(shown), "internships.csv", "text/csv")
    d2.download_button("⬇️ JSON", to_json(shown), "internships.json", "application/json")
    d3.download_button("📅 Deadlines (.ics)", to_ics(shown), "deadlines.ics", "text/calendar")
else:
    st.info("Set your profile in the sidebar and click **Find internships**. "
            "No API key? Toggle **Mock mode** to run the full pipeline offline.")

st.divider()
if mode == "paste_mode":
    st.subheader("📋 Paste Job Description")
    st.write("Copy the full text of a job posting (or its HTML source) and paste it below to test the extraction engine.")
    pasted = st.text_area("Paste here:", height=300)
    if pasted:
        st.session_state["pasted_html"] = pasted