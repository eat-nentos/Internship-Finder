from internfinder.extraction import extract

JSONLD = '<script type="application/ld+json">{"@type":"JobPosting","title":"Python Intern","hiringOrganization":{"name":"Acme"},"employmentType":"INTERN","description":"Python, Docker, REST. Stipend: ₹40,000. Duration: 6 months."}</script>'


def test_extracts_jsonld():
    p = extract({"url": "u", "html": JSONLD, "ok": True, "blocked": False})
    assert p and p.title == "Python Intern" and p.company == "Acme"
    assert "python" in p.skills_required


def test_filters_fulltime():
    html = '<script type="application/ld+json">{"@type":"JobPosting","title":"Senior Engineer","employmentType":"FULL_TIME","description":"x"}</script>'
    assert extract({"url": "u", "html": html, "ok": True, "blocked": False}) is None


def test_detects_closed():
    html = "<h1>ML Intern</h1><p>This position is no longer accepting applications.</p>"
    p = extract({"url": "u", "html": html, "ok": True, "blocked": False})
    assert p and p.status == "closed"


def test_blocked_page_returns_none():
    assert extract({"url": "u", "html": "<p>captcha</p>", "ok": True, "blocked": True}) is None