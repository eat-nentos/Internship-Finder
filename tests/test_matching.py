from internfinder.matching import rank, score_posting
from internfinder.models import JobPosting, Profile


def _posting(**kw):
    base = dict(title="Backend Intern", company="Acme", url="u", source_url="u",
                source_type="official", skills_required=["python", "docker"])
    base.update(kw)
    return JobPosting(**base)


def test_profile_drives_ranking():
    profile_a = Profile(roles=["Backend Intern"], skills=["python", "docker"])
    profile_b = Profile(roles=["Data Intern"], skills=["pandas", "pytorch"])
    p = _posting()
    score_posting(p, profile_a)
    high = p.score
    p2 = _posting()
    score_posting(p2, profile_b)
    low = p2.score
    assert high > low


def test_matched_and_missing():
    profile = Profile(roles=["Backend Intern"], skills=["python"])
    p = score_posting(_posting(), profile)
    assert "python" in p.matched_skills
    assert "docker" in p.missing_skills


def test_ranking_is_sorted():
    profile = Profile(roles=["Backend Intern"], skills=["python", "docker"])
    a = _posting(title="Backend Intern")
    b = _posting(title="Marketing Intern", skills_required=[])
    out = rank([b, a], profile)
    assert out[0].title == "Backend Intern"