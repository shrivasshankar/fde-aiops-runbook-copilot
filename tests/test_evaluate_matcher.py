"""Tests for the evaluation harness: the metric arithmetic and the leakage-free split."""

import pytest

from evaluate_matcher import (
    Example,
    Scored,
    dedupe,
    exact_repeat_share,
    load_synthetic,
    majority_baseline,
    metrics_at,
    time_split,
)
from matcher import BELOW_THRESHOLD, MATCHED, NO_CANDIDATES


def ex(i, label, text="x", day=1):
    return Example(f"E{i}", f"2026-01-{day:02d}T00:00:00+00:00", text, label)


def test_time_split_puts_only_past_in_history():
    examples = [ex(i, "L", day=d) for i, d in enumerate([5, 1, 9, 3, 7, 2, 8, 4, 6, 10])]
    history, test = time_split(examples, 0.7)
    assert len(history) == 7 and len(test) == 3
    assert max(e.time for e in history) < min(e.time for e in test)


def test_time_split_rejects_bad_fraction():
    with pytest.raises(ValueError):
        time_split([ex(1, "L")], 1.0)


def test_metrics_hand_computed():
    hist_labels = {"A", "B"}
    scored = [
        Scored(ex(1, "A"), "A", 0.95, MATCHED),            # correct, high
        Scored(ex(2, "A"), "B", 0.90, MATCHED),            # wrong, high
        Scored(ex(3, "B"), "B", 0.60, MATCHED),            # correct, low
        Scored(ex(4, "B"), None, 0.0, NO_CANDIDATES),     # in scope, no candidate
        Scored(ex(5, "Z"), "A", 0.70, MATCHED),            # out of scope -> false suggestion
        Scored(ex(6, "Z"), None, 0.30, BELOW_THRESHOLD),   # out of scope, low
    ]
    m = metrics_at(scored, hist_labels, 0.85)
    assert (m["suggested"], m["correct"]) == (2, 1)
    assert m["precision"] == pytest.approx(1 / 2)
    assert m["recall"] == pytest.approx(1 / 4)           # 4 in-scope items
    assert m["recall_excl_nc"] == pytest.approx(1 / 3)   # issue #1 definition drops item 4
    assert m["coverage"] == pytest.approx(2 / 6)
    assert m["false_on_oos"] == 0

    m = metrics_at(scored, hist_labels, 0.5)
    assert (m["suggested"], m["correct"], m["false_on_oos"]) == (4, 2, 1)
    assert m["precision"] == pytest.approx(2 / 4)


def test_metrics_with_no_suggestions_reports_none_not_zero():
    m = metrics_at([Scored(ex(1, "A"), None, 0.0, NO_CANDIDATES)], {"A"}, 0.9)
    assert m["precision"] is None
    assert m["recall"] == 0.0


def test_dedupe_and_repeat_share_use_normalized_text():
    a = ex(1, "L", "timeout after 30s on 10.0.0.1")
    b = ex(2, "L", "timeout after 45s on 10.0.0.2")  # same after normalization
    c = ex(3, "L", "disk full")
    assert dedupe([a, b, c]) == [a, c]
    assert exact_repeat_share([a], [b, c]) == pytest.approx(0.5)


def test_majority_baseline():
    label, acc = majority_baseline([ex(1, "A"), ex(2, "A"), ex(3, "B")], [ex(4, "A"), ex(5, "B")])
    assert (label, acc) == ("A", 0.5)


def test_synthetic_dataset_loads_and_is_flagged():
    import json
    from matcher import DEFAULT_HISTORY_PATH

    raw = json.loads(DEFAULT_HISTORY_PATH.read_text())
    assert raw["_synthetic"] is True
    assert len(load_synthetic()) >= 20
