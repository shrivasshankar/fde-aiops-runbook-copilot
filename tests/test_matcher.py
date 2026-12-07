"""Unit tests for matcher.py.

The tickets below are tiny hand-written fixtures for testing behaviour only; they are
not meant to look like a realistic dataset.
"""

import json
from pathlib import Path

import pytest

from matcher import (
    BELOW_THRESHOLD,
    MATCHED,
    NO_CANDIDATES,
    HistoricalTicket,
    MatchResult,
    TfidfMatcher,
    load_threshold,
    load_tickets,
    normalize,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

HISTORY = [
    HistoricalTicket("T1", "Worker thread pool exhausted, heap usage 97% on app-node-01", "RB-104", "2026-01-10T08:00:00Z"),
    HistoricalTicket("T2", "Database connection pool timeout after 30s to 192.0.2.10:5432", "RB-108", "2026-01-12T09:00:00Z"),
    HistoricalTicket("T3", "Disk full: /var/log at 100% usage, write failed", "RB-112", "2026-01-15T10:00:00Z"),
    HistoricalTicket("T4", "TLS certificate expired for api.example.com handshake failed", "RB-115", "2026-01-20T11:00:00Z"),
]


@pytest.fixture
def matcher():
    return TfidfMatcher(HISTORY, threshold=0.85)


# --- normalization -----------------------------------------------------------------


def test_normalize_collapses_volatile_values():
    a = normalize("2026-03-01T12:00:05Z timeout after 30s connecting to 10.0.0.5:5432 on db-prod-03")
    b = normalize("2026-04-11 07:45:59 timeout after 45s connecting to 198.51.100.7:6543 on db-prod-17")
    assert a == b
    assert a == ["<ts>", "timeout", "after", "<dur>", "connecting", "<ip>", "<host>"]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("addr 0x7ffde4a3", ["addr", "<hex>"]),
        ("trace 550e8400-e29b-41d4-a716-446655440000", ["trace", "<hex>"]),
        ("freed 4.2 GiB", ["freed", "<size>"]),
        ("host web01.corp.internal down", ["host", "<host>", "down"]),
        ("retry 3 of 5", ["retry", "<num>", "<num>"]),
        # Regression: digits glued to identifiers must not become unique rare tokens.
        ("deleting blk_449049393237281194 in subdir62", ["deleting", "blk", "<num>", "subdir", "<num>"]),
        ("deleting blk_-1046472716157313227 in subdir7", ["deleting", "blk", "<num>", "subdir", "<num>"]),
        # Pure-digit runs of any length are numbers, not hex.
        ("size 1234567 vs 12345678", ["size", "<num>", "vs", "<num>"]),
        # Java class names are signal, not hostnames, and must survive.
        ("org.apache.hadoop.hdfs error", ["org", "apache", "hadoop", "hdfs", "error"]),
    ],
)
def test_normalize_placeholders(raw, expected):
    assert normalize(raw) == expected


def test_normalize_drops_stopwords_and_lowercases():
    assert normalize("The Disk IS Full") == ["disk", "full"]


@pytest.mark.parametrize("bad", ["", "   \n\t", None, 42])
def test_normalize_bad_input_returns_empty(bad):
    assert normalize(bad) == []


# --- matching: the three outcomes --------------------------------------------------


def test_exact_match(matcher):
    result = matcher.match(HISTORY[2].text)
    assert result == ("RB-112", 1.0, MATCHED)  # NamedTuple compares equal to a plain tuple
    assert isinstance(result, MatchResult)


def test_paraphrase_with_different_volatile_values_matches(matcher):
    # Different port, IP, duration: normalization makes it identical to T2.
    result = matcher.match("database connection pool timeout after 12s to 203.0.113.44:6432")
    assert result.status == MATCHED
    assert result.runbook_id == "RB-108"


def test_partial_overlap_is_below_threshold(matcher):
    # Shares "failed" and "certificate" with T4 but is mostly a different story.
    result = matcher.match("client certificate rotation job failed during nightly batch scheduling")
    assert result.status == BELOW_THRESHOLD
    assert result.runbook_id is None
    assert 0.0 < result.score < 0.85


def test_unrelated_text_has_no_candidates(matcher):
    assert matcher.match("printer jammed in building seven") == (None, 0.0, NO_CANDIDATES)


@pytest.mark.parametrize("bad", ["", "   ", None, 12345, "10.0.0.1 30s 2026-01-01"])
def test_empty_or_signal_free_input_has_no_candidates(matcher, bad):
    # Blank, non-string, or placeholder-only input must fail closed without raising.
    assert matcher.match(bad) == (None, 0.0, NO_CANDIDATES)


def test_empty_history_has_no_candidates():
    assert TfidfMatcher([]).match("disk full") == (None, 0.0, NO_CANDIDATES)


def test_threshold_boundary_is_inclusive(matcher):
    score = matcher.rank("disk full write failed", k=1)[0].score
    assert matcher.match("disk full write failed", threshold=score).status == MATCHED
    assert matcher.match("disk full write failed", threshold=min(1.0, score + 1e-6)).status == BELOW_THRESHOLD


def test_unseen_query_terms_lower_the_score(matcher):
    # Design choice: novel words count toward the query norm, so a mostly-new log
    # cannot score 1.0 just because it shares one rare word with a ticket.
    short = matcher.rank("disk full", k=1)[0].score
    padded = matcher.rank("disk full quasar nebula photon spectrograph", k=1)[0].score
    assert padded < short


# --- ties and determinism ----------------------------------------------------------


def _tied_history(order):
    text = "kafka consumer lag exceeded limit"
    rows = [
        HistoricalTicket("A", text, "RB-200", "2026-02-01T00:00:00Z"),
        HistoricalTicket("B", text, "RB-100", "2026-03-01T00:00:00Z"),  # most recent
        HistoricalTicket("C", text, "RB-050", "2026-01-01T00:00:00Z"),
    ]
    return [rows[i] for i in order]


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 2, 0)])
def test_tie_broken_by_most_recent_resolved_at(order):
    m = TfidfMatcher(_tied_history(order))
    assert m.match("kafka consumer lag exceeded limit") == ("RB-100", 1.0, MATCHED)
    assert [c.runbook_id for c in m.rank("kafka consumer lag exceeded limit", k=3)] == ["RB-100", "RB-200", "RB-050"]


def test_tie_on_score_and_time_broken_by_runbook_id():
    text = "redis eviction storm"
    hist = [
        HistoricalTicket("X", text, "RB-900", "2026-02-01T00:00:00Z"),
        HistoricalTicket("Y", text, "RB-300", "2026-02-01T00:00:00Z"),
    ]
    assert TfidfMatcher(hist).match(text).runbook_id == "RB-300"
    assert TfidfMatcher(list(reversed(hist))).match(text).runbook_id == "RB-300"


# --- rank() ------------------------------------------------------------------------


def test_rank_returns_distinct_runbooks_best_first(matcher):
    ranked = matcher.rank("pool timeout heap usage", k=5)
    assert len({c.runbook_id for c in ranked}) == len(ranked)
    assert [c.score for c in ranked] == sorted((c.score for c in ranked), reverse=True)


def test_rank_k_limits(matcher):
    assert matcher.rank("disk full", k=0) == []
    assert len(matcher.rank("pool timeout heap usage failed", k=1)) == 1


def test_rank_can_return_duplicate_runbooks():
    hist = [
        HistoricalTicket("1", "disk full on var log", "RB-112", "2026-01-01T00:00:00Z"),
        HistoricalTicket("2", "disk full on tmp", "RB-112", "2026-01-02T00:00:00Z"),
    ]
    m = TfidfMatcher(hist)
    assert len(m.rank("disk full", k=5)) == 1
    assert len(m.rank("disk full", k=5, distinct_runbooks=False)) == 2


# --- construction errors (setup time, a human is watching) -------------------------


def test_invalid_threshold_rejected():
    with pytest.raises(ValueError):
        TfidfMatcher(HISTORY, threshold=1.5)


def test_duplicate_ticket_ids_rejected():
    with pytest.raises(ValueError):
        TfidfMatcher([HISTORY[0], HISTORY[0]])


# --- config and data loading -------------------------------------------------------


def test_threshold_read_from_repo_contract():
    assert load_threshold(REPO_ROOT / "runbook-contract.yaml") == 0.85


def test_threshold_loader_rejects_missing_key(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("governance:\n  pii_exposure: false\n")
    with pytest.raises(ValueError):
        load_threshold(p)


def test_threshold_loader_accepts_inline_comment(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("governance:\n  min_confidence_threshold: 0.92  # high-risk DB\n")
    assert load_threshold(p) == 0.92


def test_load_tickets_accepts_list_or_wrapped(tmp_path):
    row = {"ticket_id": "1", "text": "x", "runbook_id": "RB-1", "resolved_at": "2026-01-01T00:00:00Z"}
    (tmp_path / "a.json").write_text(json.dumps([row]))
    (tmp_path / "b.json").write_text(json.dumps({"_synthetic": True, "tickets": [row]}))
    assert load_tickets(tmp_path / "a.json") == load_tickets(tmp_path / "b.json")
