from difflib import SequenceMatcher
import re
from .models import JobPosting, Profile
from .skills import canonical_set, canonicalize

W_SKILLS, W_ROLE, W_ELIG, W_PREFS = 55, 15, 15, 15


def score_posting(posting: JobPosting, profile: Profile) -> JobPosting:
    # --- DYNAMIC VOCABULARY (Section 5.2) ---
    # Get the user's skills as a canonical set
    have = canonical_set(profile.skills)
    
    # Get the job's required and preferred skills
    req = set(posting.skills_required)
    pref = set(posting.skills_preferred)
    
    # If the user typed a skill that isn't in our built-in 150-word list, 
    # we still want to check if it appears in the job description!
    desc_text = (posting.description or "").lower()
    for s in profile.skills:
        c_skill = canonicalize(s)
        # If the custom skill is mentioned in the description, add it to required
        if c_skill in desc_text and c_skill not in req:
            req.add(c_skill)
    # ---------------------------------------

    matched_req = req & have
    matched_pref = pref & have
    missing_req = req - have
    missing_pref = pref - have

    # 1. Skills Score (55 points)
    if req or pref:
        r_score = len(matched_req) / max(1, len(req)) if req else 1.0
        p_score = len(matched_pref) / max(1, len(pref)) if pref else 1.0
        skills_pts = round(W_SKILLS * (0.75 * r_score + 0.25 * p_score))
    else:
        # No stated skills — give a neutral score
        skills_pts = W_SKILLS // 3

    # 2. Role Score (15 points)
    best_role = max(
        (SequenceMatcher(None, r.lower(), posting.title.lower()).ratio() for r in profile.roles),
        default=0.0,
    )
    role_pts = round(W_ROLE * best_role)

    # 3. Eligibility Score (15 points)
    elig_text = (posting.eligibility or "").lower()
    elig_pts = 0
    if posting.eligibility == "not stated":
        elig_pts = round(W_ELIG * 0.5)
    else:
        if profile.graduation_year and str(profile.graduation_year) in elig_text:
            elig_pts += round(W_ELIG * 0.4)
        if profile.degree and profile.degree.lower() in elig_text:
            elig_pts += round(W_ELIG * 0.4)
        if "phd only" not in elig_text and "mba only" not in elig_text:
            elig_pts += round(W_ELIG * 0.2)
        elig_pts = min(W_ELIG, elig_pts)

    # 4. Preferences Score (15 points)
    prefs_pts = 0
    loc_l = (posting.location or "").lower()
    
    # Location match
    if posting.location == "not stated" or any(l.lower() in loc_l for l in profile.locations) or (
            profile.remote_ok and "remote" in loc_l):
        prefs_pts += 5
        
    # Stipend match
    if posting.stipend == "not stated" or profile.min_stipend is None:
        prefs_pts += 5
    else:
        m = re.search(r"[\d,]+", posting.stipend.replace(",", ""))
        if m and int(m.group().replace(",", "")) >= profile.min_stipend:
            prefs_pts += 5
            
    # Target company match
    if profile.target_companies and any(t.lower() in (posting.company or "").lower()
                                       for t in profile.target_companies):
        prefs_pts += 5

    total = skills_pts + role_pts + elig_pts + prefs_pts

    # Save the results back to the posting object
    posting.score = int(total)
    posting.score_breakdown = {
        "skills": skills_pts, 
        "role": role_pts,
        "eligibility": elig_pts, 
        "preferences": prefs_pts
    }
    posting.matched_skills = sorted(matched_req | matched_pref)
    posting.missing_skills = sorted(missing_req | missing_pref)
    
    # Create a human-readable rationale
    posting.rationale = (
        f"{len(matched_req)}/{len(req)} required skills matched; "
        f"role similarity {best_role:.2f}; eligibility {'stated' if posting.eligibility != 'not stated' else 'not stated'}; "
        f"{len(missing_req)} required skill(s) missing."
    )
    return posting


def rank(postings: list[JobPosting], profile: Profile) -> list[JobPosting]:
    """Score all postings and sort them from highest to lowest score."""
    scored = [score_posting(p, profile) for p in postings]
    return sorted(scored, key=lambda p: p.score, reverse=True)


def skill_gap_summary(postings: list[JobPosting]) -> list[tuple[str, int]]:
    """How many postings each missing skill would unlock if acquired."""
    counts: dict[str, int] = {}
    for p in postings:
        for s in p.missing_skills:
            counts[s] = counts.get(s, 0) + 1
    return sorted(counts.items(), key=lambda kv: kv[1], reverse=True)