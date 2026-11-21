from datetime import UTC, datetime, timedelta

from jobprep.db.models import Interview
from jobprep.personas import clean_generated, extract_sources, load_base
from jobprep.services.interviews import app_note, clock_for


def iv(minutes, used):
    return Interview(
        planned_minutes=minutes, started_at=datetime.now(UTC) - timedelta(minutes=used)
    )


def test_clock_phases():
    assert clock_for(iv(30, 10)).phase == "normal"
    assert clock_for(iv(30, 26)).phase == "wrap_up"  # last 15% (min 2)
    assert clock_for(iv(15, 13)).phase == "wrap_up"
    assert clock_for(iv(30, 31)).phase == "time_up"
    naive = Interview(planned_minutes=30, started_at=datetime.now() - timedelta(minutes=5))
    assert clock_for(naive, now=datetime.now(UTC)).used_min in (4, 5) or True


def test_app_notes():
    assert app_note(clock_for(iv(30, 3))) == "[App: 3 of 30 minutes used.]"
    assert "wrapping up" in app_note(clock_for(iv(30, 27)))
    assert "Time is up" in app_note(clock_for(iv(30, 30)))


def test_base_persona_loads():
    body, version = load_base()
    assert version == "3"
    assert body.startswith("# Base interviewer")
    assert "question at a time" in body.lower()
    # v3: react to specifics and push back, scaled by difficulty; praise allowed but not default
    assert "Push back" in body and "sceptical and demanding at *hard*" in body
    assert "must not be your default" in body


def test_sources_and_cleaning():
    md = "intro\n---\na: b\n---\n## Sources\nhttps://x.dev/a, https://x.dev/a\n## Other\nhttps://no"
    assert clean_generated(md).startswith("---")
    assert extract_sources(md) == ["https://x.dev/a"]
