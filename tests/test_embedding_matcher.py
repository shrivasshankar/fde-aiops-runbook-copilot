"""Tests for the optional EmbeddingMatcher.

Most tests use a tiny fake encoder, so they check the wiring (contract, tie-break,
negative-cosine handling) without downloading a model. They need numpy, which only the
optional 'embeddings' extra installs, so they are skipped in the stdlib-only CI job.
The last test loads the real pinned model and runs only if model2vec is installed.
"""

import pytest

np = pytest.importorskip("numpy")

from matcher import (  # noqa: E402
    BELOW_THRESHOLD,
    MATCHED,
    NO_CANDIDATES,
    EmbeddingMatcher,
    HistoricalTicket,
)


class LetterBagModel:
    """Fake encoder: a 26-dim vector of letter counts. Deterministic and offline."""

    def encode(self, texts):
        out = np.zeros((len(texts), 26))
        for i, t in enumerate(texts):
            for ch in t:
                if "a" <= ch <= "z":
                    out[i, ord(ch) - 97] += 1
        return out


class FixedModel:
    """Fake encoder returning preset vectors, for exact-score tests."""

    def __init__(self, table):
        self.table = table

    def encode(self, texts):
        return np.array([self.table[t] for t in texts], dtype=float)


HISTORY = [
    HistoricalTicket("T1", "disk full on var log", "RB-112", "2026-01-01T00:00:00Z"),
    HistoricalTicket("T2", "certificate expired handshake", "RB-115", "2026-01-02T00:00:00Z"),
]


def test_exact_match_and_contract():
    m = EmbeddingMatcher(HISTORY, threshold=0.85, model=LetterBagModel())
    assert m.match("disk full on var log") == ("RB-112", 1.0, MATCHED)


@pytest.mark.parametrize("bad", ["", "   ", None, 7, "10.0.0.1 30s"])
def test_bad_input_has_no_candidates(bad):
    m = EmbeddingMatcher(HISTORY, model=LetterBagModel())
    assert m.match(bad) == (None, 0.0, NO_CANDIDATES)


def test_empty_history_has_no_candidates():
    assert EmbeddingMatcher([], model=LetterBagModel()).match("disk full") == (None, 0.0, NO_CANDIDATES)


def test_below_threshold():
    m = EmbeddingMatcher(HISTORY, threshold=0.99, model=LetterBagModel())
    r = m.match("disk nearly full")
    assert r.status == BELOW_THRESHOLD and r.runbook_id is None and 0 < r.score < 0.99


def test_negative_cosine_is_not_a_candidate():
    hist = [HistoricalTicket("A", "alpha", "RB-1", "2026-01-01T00:00:00Z")]
    model = FixedModel({"alpha": [1.0, 0.0], "beta": [-1.0, 0.0], "gamma": [0.0, 1.0]})
    m = EmbeddingMatcher(hist, model=model)
    assert m.match("beta") == (None, 0.0, NO_CANDIDATES)   # cosine -1
    assert m.match("gamma") == (None, 0.0, NO_CANDIDATES)  # cosine 0


def test_zero_vector_does_not_crash():
    hist = [HistoricalTicket("A", "alpha", "RB-1", "2026-01-01T00:00:00Z")]
    m = EmbeddingMatcher(hist, model=FixedModel({"alpha": [0.0, 0.0], "beta": [1.0, 0.0]}))
    assert m.match("beta") == (None, 0.0, NO_CANDIDATES)


def test_shared_tie_break_applies():
    hist = [
        HistoricalTicket("A", "same text", "RB-200", "2026-02-01T00:00:00Z"),
        HistoricalTicket("B", "same text", "RB-100", "2026-03-01T00:00:00Z"),
    ]
    m = EmbeddingMatcher(hist, model=LetterBagModel())
    assert m.match("same text").runbook_id == "RB-100"  # most recent wins


def test_real_pinned_model_loads_and_scores():
    pytest.importorskip("model2vec")
    m = EmbeddingMatcher(HISTORY, threshold=0.85)
    assert m.match("disk full on var log") == ("RB-112", 1.0, MATCHED)
    assert m.rank("certificate expired", k=1)[0].runbook_id == "RB-115"
