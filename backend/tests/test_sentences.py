from jobprep.llm.sentences import SentenceSplitter


def run(chunks):
    sp = SentenceSplitter()
    out = []
    for c in chunks:
        out += sp.feed(c)
    return out + sp.flush()


def test_splits_across_chunks():
    assert run(["Hi the", "re. How are", " you? Good"]) == ["Hi there.", "How are you?", "Good"]


def test_abbreviations_and_decimals():
    text = "We used Redis, e.g. for caching. Latency fell 3.5x! Next question."
    assert run([text]) == [
        "We used Redis, e.g. for caching.",
        "Latency fell 3.5x!",
        "Next question.",
    ]


def test_initials_and_newlines():
    assert run(["Talk to J. Smith today.\nThen me."]) == ["Talk to J. Smith today.", "Then me."]


def test_waits_for_whitespace_before_emitting():
    sp = SentenceSplitter()
    assert sp.feed("Done.") == []  # could still be "Done.js"
    assert sp.feed(" Next") == ["Done."]
