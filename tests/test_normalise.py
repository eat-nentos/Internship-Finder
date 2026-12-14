from internfinder.models import JobPosting
from internfinder.normalise import dedupe, parse_date


def _p(**kw):
    base = dict(title="Python Intern", company="Acme", url="u", source_url="u", source_type="official")
    base.update(kw)
    return JobPosting(**base)


def test_parse_iso():
    assert parse_date("2027-01-31") == "2027-01-31"


def test_parse_day_first_india():
    assert parse_date("15/01/2027") == "2027-01-15"


def test_parse_rolling():
    assert parse_date("rolling") == "rolling"
    assert parse_date("open until filled") == "rolling"


def test_parse_not_stated():
    assert parse_date("") == "not stated"
    assert parse_date("soon") == "not stated"


def test_dedupe_prefers_official():
    a = _p(url="https://linkedin.com/x", source_type="job_board")
    b = _p(url="https://acme.com/careers", source_type="official")
    out = dedupe([a, b])
    assert len(out) == 1
    assert out[0].url == b.url


def test_dedupe_keeps_distinct_roles():
    a = _p(title="Python Intern", company="Acme")
    b = _p(title="Data Intern", company="Acme")
    assert len(dedupe([a, b])) == 2