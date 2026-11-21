"""Company research is the costliest call: fewer searches, and reuse per company."""

from datetime import UTC, datetime, timedelta

from jobprep.db.models import Persona
from tests.fixtures import PERSONA_MD


def job(client, company, role="Backend Engineer", description="APIs"):
    r = client.post(
        "/api/jobs", json={"company": company, "role_title": role, "description": description}
    )
    assert r.status_code in (200, 201), r.text
    return r.json()


def build(client, fake, j):
    fake.replies = [PERSONA_MD]
    r = client.post(f"/api/jobs/{j['id']}/persona")
    assert r.status_code in (200, 201), r.text
    return fake.requests[-1]


def test_same_company_reuses_research(app, client, fake):
    first = build(client, fake, job(client, "Acme"))
    assert first.web_search_max_uses == 2
    assert first.effort == "medium"

    # Another role at the same company (any casing/spacing): no web search, earlier notes reused.
    again = build(client, fake, job(client, "  acme ", role="Frontend Engineer"))
    assert again.web_search_max_uses is None
    user_msg = again.messages[0].content
    assert "<earlier_notes>" in user_msg and "acme.example/engineering" in user_msg
    assert "earlier notes for this company" in again.system[0].text

    # A different company is researched.
    other = build(client, fake, job(client, "Globex"))
    assert other.web_search_max_uses == 2


def test_old_or_unresearched_notes_are_not_reused(app, client, fake):
    build(client, fake, job(client, "Initech"))
    with app.state.db.session_factory() as db:
        for p in db.query(Persona):
            p.created_at = datetime.now(UTC) - timedelta(days=31)
        db.commit()
    stale = build(client, fake, job(client, "Initech", role="SRE"))
    assert stale.web_search_max_uses == 2  # older than 30 days: research again

    # Notes made without research (no sources) don't count as research to reuse.
    fake.replies = [
        PERSONA_MD.split("## Sources")[0]
        + "## Sources\nNone (built from the job description only)."
    ]
    client.post(f"/api/jobs/{job(client, 'Hooli')['id']}/persona")
    fresh = build(client, fake, job(client, "Hooli", role="SRE"))
    assert fresh.web_search_max_uses == 2


def test_notes_are_kept_short(app, client, fake):
    req = build(client, fake, job(client, "Acme"))
    system = req.system[0].text
    assert "at most 450 words" in system
    assert "## How you speak" not in system  # the full interviewer manual isn't sent
    assert len(system) < 3000
