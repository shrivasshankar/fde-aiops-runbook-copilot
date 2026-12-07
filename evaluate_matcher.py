"""
Track A evaluation harness: how good is matcher.py, and at what threshold?

For each threshold we report precision, recall and coverage, which together show the
accuracy-vs-coverage trade-off of the confidence gate. Standard library only.

Method
------
* Split by TIME, never at random. Examples are sorted by timestamp (Loghub: line
  order); the oldest `train_frac` become the matcher's history and the newest the test
  set. In production you only ever have the past; a random split would let future
  near-duplicates leak into history and inflate the scores.
* The matcher (vocabulary + IDF) is fitted on the history only.
* A test item is IN SCOPE if its true label appears in the history (a recurring
  incident). Out-of-scope items have no correct runbook to suggest, so the only right
  answer is to abstain; any suggestion on them counts as a false suggestion.

Metrics at threshold t (a "suggestion" is a MATCHED result with score >= t):
    precision        = correct suggestions / suggestions          (trust)
    recall           = correct suggestions / in-scope test items  (missed fixes count)
    recall_excl_nc   = correct / in-scope items that had any candidate
                       (issue #1's definition: NO_CANDIDATES rows are excluded from the
                       denominator; this can only be >= recall, so we print both)
    coverage         = suggestions / all test items               (how often it speaks)
    false_on_oos     = suggestions on out-of-scope items

Also reported, because logs repeat heavily: the same table on the DEDUPLICATED test
set (one item per distinct normalized text), the share of test items that are exact
normalized repeats of a history item, and a majority-class baseline.

Usage
-----
    python evaluate_matcher.py --dataset synthetic
    python evaluate_matcher.py --dataset synthetic --method embedding   # optional extra
    python scripts/fetch_loghub.py            # downloads ~1.7 MB, see data/README.md
    python evaluate_matcher.py --dataset loghub --csv-dir results
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from matcher import (
    DEFAULT_HISTORY_PATH,
    EMBEDDING_MODEL,
    NO_CANDIDATES,
    HistoricalTicket,
    TfidfMatcher,
    load_tickets,
    normalize,
)

DEFAULT_THRESHOLDS = [0.0] + [round(0.50 + 0.05 * i, 2) for i in range(10)]  # 0.0 = no gate
LOGHUB_DIR = Path(__file__).parent / "data" / "external" / "loghub"
LOGHUB_SYSTEMS = ["Linux", "OpenSSH", "Apache", "Zookeeper", "HDFS"]


@dataclass(frozen=True)
class Example:
    id: str
    time: str  # ISO-8601; only used for ordering and the matcher's tie-break
    text: str
    label: str


@dataclass(frozen=True)
class Scored:
    example: Example
    predicted: str | None
    score: float
    status: str


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def load_synthetic(path: Path = DEFAULT_HISTORY_PATH) -> list[Example]:
    return [Example(t.ticket_id, t.resolved_at, t.text, t.runbook_id) for t in load_tickets(path)]


def load_loghub(system: str, directory: Path = LOGHUB_DIR) -> list[Example]:
    """Read <system>_2k.log_structured.csv: Content is the text, EventId the label.

    The 2k samples are contiguous slices of chronological log files, but their
    timestamp columns differ per system (and some lack a year), so LineId order is
    used as time. The ISO time we build from it is an ordering proxy, not a real time.
    """
    path = directory / f"{system}_2k.log_structured.csv"
    base = datetime(2000, 1, 1, tzinfo=timezone.utc)
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.DictReader(f))
    return [
        Example(
            id=f"{system}-{r['LineId']}",
            time=(base + timedelta(seconds=int(r["LineId"]))).isoformat(),
            text=r["Content"],
            label=f"{system}:{r['EventId']}",
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Splitting, scoring, metrics
# ---------------------------------------------------------------------------


def time_split(examples: list[Example], train_frac: float = 0.7) -> tuple[list[Example], list[Example]]:
    if not 0.0 < train_frac < 1.0:
        raise ValueError("train_frac must be strictly between 0 and 1")
    ordered = sorted(examples, key=lambda e: (datetime.fromisoformat(e.time), e.id))
    cut = round(len(ordered) * train_frac)
    return ordered[:cut], ordered[cut:]


def build_matcher(history: list[Example], ngram_max: int = 1, method: str = "tfidf", model=None):
    tickets = [HistoricalTicket(e.id, e.text, e.label, e.time) for e in history]
    if method == "embedding":
        from matcher import EmbeddingMatcher  # optional extra, imported only when asked for

        return EmbeddingMatcher(tickets, threshold=0.0, model=model)
    return TfidfMatcher(tickets, threshold=0.0, ngram_max=ngram_max)


def score_all(matcher: TfidfMatcher, test: list[Example]) -> list[Scored]:
    """Score each test item once; thresholds are applied afterwards in metrics_at()."""
    out = []
    for e in test:
        r = matcher.match(e.text, threshold=0.0)
        out.append(Scored(e, r.runbook_id, r.score, r.status))
    return out


def metrics_at(scored: list[Scored], history_labels: set[str], t: float) -> dict:
    n = len(scored)
    in_scope = [s for s in scored if s.example.label in history_labels]
    suggested = [s for s in scored if s.status != NO_CANDIDATES and s.score >= t]
    correct = [s for s in suggested if s.predicted == s.example.label]
    in_scope_with_cand = [s for s in in_scope if s.status != NO_CANDIDATES]

    def ratio(a: int, b: int) -> float | None:
        return a / b if b else None

    return {
        "threshold": t,
        "n_test": n,
        "n_in_scope": len(in_scope),
        "suggested": len(suggested),
        "correct": len(correct),
        "precision": ratio(len(correct), len(suggested)),
        "recall": ratio(len(correct), len(in_scope)),
        "recall_excl_nc": ratio(len(correct), len(in_scope_with_cand)),
        "coverage": ratio(len(suggested), n),
        "false_on_oos": sum(1 for s in suggested if s.example.label not in history_labels),
    }


def dedupe(test: list[Example]) -> list[Example]:
    """Keep the first test item for each distinct normalized text."""
    seen: set[tuple[str, ...]] = set()
    out = []
    for e in test:
        key = tuple(normalize(e.text))
        if key not in seen:
            seen.add(key)
            out.append(e)
    return out


def exact_repeat_share(history: list[Example], test: list[Example]) -> float | None:
    hist_keys = {tuple(normalize(e.text)) for e in history}
    return sum(tuple(normalize(e.text)) in hist_keys for e in test) / len(test) if test else None


def majority_baseline(history: list[Example], test: list[Example]) -> tuple[str, float | None]:
    """Always suggest the most common history label. Its precision = its accuracy."""
    label, _ = Counter(e.label for e in history).most_common(1)[0]
    return label, (sum(e.label == label for e in test) / len(test) if test else None)


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:5.1f}%"


def format_table(rows: list[dict]) -> str:
    head = "| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |"
    sep = "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    lines = [head, sep]
    for r in rows:
        thr = "none" if r["threshold"] == 0.0 else f"{r['threshold']:.2f}"
        lines.append(
            f"| {thr} | {r['suggested']}/{r['n_test']} | {_pct(r['coverage'])} | {_pct(r['precision'])} "
            f"| {_pct(r['recall'])} | {_pct(r['recall_excl_nc'])} | {r['false_on_oos']} |"
        )
    return "\n".join(lines)


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def evaluate(
    name: str,
    examples: list[Example],
    train_frac: float,
    ngram_max: int,
    thresholds: list[float],
    csv_dir: Path | None,
    method: str = "tfidf",
    model=None,
) -> None:
    history, test = time_split(examples, train_frac)
    hist_labels = {e.label for e in history}
    matcher = build_matcher(history, ngram_max, method, model)
    test_unique = dedupe(test)
    in_scope = sum(e.label in hist_labels for e in test)
    base_label, base_acc = majority_baseline(history, test)

    config = f"method=embedding ({EMBEDDING_MODEL})" if method == "embedding" else f"method=tfidf, ngram_max={ngram_max}"
    print(f"\n## {name}  ({config}, time split {train_frac:.0%} history / {1 - train_frac:.0%} test)\n")
    print(f"- history: {len(history)} items, {len(hist_labels)} distinct labels")
    print(f"- test: {len(test)} items ({in_scope} in scope, {len(test) - in_scope} out of scope); "
          f"{len(test_unique)} distinct after normalization")
    print(f"- test items that exactly repeat a history item after normalization: {_pct(exact_repeat_share(history, test))}")
    print(f"- majority-class baseline (always '{base_label}'): precision {_pct(base_acc)} at 100% coverage\n")

    for label, subset in (("all test items", test), ("deduplicated test items", test_unique)):
        scored = score_all(matcher, subset)
        rows = [metrics_at(scored, hist_labels, t) for t in thresholds]
        print(f"### {label}\n")
        print(format_table(rows))
        print()
        if csv_dir is not None:
            slug = name.lower().replace(" ", "_").replace(":", "_")
            suffix = "all" if subset is test else "dedup"
            tag = "embedding" if method == "embedding" else f"ngram{ngram_max}"
            write_csv(rows, csv_dir / f"{slug}_{tag}_{suffix}.csv")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", choices=["synthetic", "loghub"], default="synthetic")
    p.add_argument("--systems", nargs="+", default=LOGHUB_SYSTEMS, help="Loghub systems to evaluate")
    p.add_argument("--train-frac", type=float, default=0.7)
    p.add_argument("--method", choices=["tfidf", "embedding"], default="tfidf",
                   help="embedding needs the optional extra: pip install '.[embeddings]'")
    p.add_argument("--ngram-max", type=int, default=1, help="TF-IDF only: 1 = unigrams, 2 = unigrams + bigrams")
    p.add_argument("--csv-dir", type=Path, default=None, help="also write one CSV per table here")
    args = p.parse_args(argv)
    # Load the embedding model once and reuse it for every dataset/system.
    model = None
    if args.method == "embedding":
        from matcher import load_embedding_model

        model = load_embedding_model()

    if args.dataset == "synthetic":
        print("# SYNTHETIC smoke test - hand-written data, NOT evidence of real-world accuracy")
        evaluate("synthetic", load_synthetic(), args.train_frac, args.ngram_max, DEFAULT_THRESHOLDS, args.csv_dir, args.method, model)
        return 0

    print("# Loghub 2k structured samples (https://github.com/logpai/loghub; research/academic use)")
    print("# Proxy task: retrieve the log TEMPLATE (EventId) of a new line, not a runbook.")
    for system in args.systems:
        try:
            examples = load_loghub(system)
        except FileNotFoundError:
            print(f"\n{system}: data not found in {LOGHUB_DIR}; run scripts/fetch_loghub.py first", file=sys.stderr)
            return 1
        evaluate(f"loghub {system}", examples, args.train_frac, args.ngram_max, DEFAULT_THRESHOLDS, args.csv_dir, args.method, model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
