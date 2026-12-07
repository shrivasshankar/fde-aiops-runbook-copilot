"""
Track A: Log / Ticket Similarity Matcher (Python standard library only).

Given the text of a new incident (an error log line or ticket description), find the
most similar *historical, resolved* tickets and suggest the runbook that fixed them.
If the best match is not similar enough, fail closed: suggest nothing.

Pipeline
--------
1. normalize()  - lowercase and replace volatile values (timestamps, IPs, durations,
                  hex IDs, hostnames, numbers) with placeholders such as <ip>, so that
                  "timeout after 30s on 10.0.0.5" and "timeout after 45s on 10.0.0.9"
                  become the same token sequence.
2. TF-IDF       - weight each token by how rare it is in the *historical* tickets.
                  A token that appears in every ticket ("error") says little; a rare
                  one ("oomkilled") says a lot.
3. Cosine       - compare the query vector to every historical ticket vector.
                  Score is in [0, 1]; 1.0 means the same weighted token mix.
4. Rank & gate  - sort deterministically, then apply the confidence threshold.

Return contract (from issue #1), never raises for bad query input:
    MatchResult(runbook_id, score, "MATCHED")        best score >= threshold
    MatchResult(None,       score, "BELOW_THRESHOLD") best score <  threshold
    MatchResult(None,       0.0,   "NO_CANDIDATES")   nothing comparable at all
                                                      (empty/blank/placeholder-only
                                                      input, empty history, or no
                                                      shared tokens)

Important: the score is a *similarity*, not a probability. A threshold of 0.85 does
NOT mean "85% likely correct". Use evaluate_matcher.py to measure what precision a
given threshold actually buys on real data.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, NamedTuple

MATCHED = "MATCHED"
BELOW_THRESHOLD = "BELOW_THRESHOLD"
NO_CANDIDATES = "NO_CANDIDATES"

# Scores are rounded before they are compared or returned. Without this, two texts
# that are "equally" similar can differ in the 16th decimal place due to floating-point
# summation order, and the documented tie-break rule would never actually fire.
SCORE_DECIMALS = 6

DEFAULT_CONTRACT_PATH = Path(__file__).with_name("runbook-contract.yaml")
DEFAULT_HISTORY_PATH = Path(__file__).parent / "data" / "historical_tickets.json"


# ---------------------------------------------------------------------------
# 1. Normalization
# ---------------------------------------------------------------------------

# Order matters: the more specific patterns run first so that, for example, the
# digits inside a timestamp are not first turned into separate <num> tokens.
_NOT_PART_OF_TOKEN = r"(?![\w.-])"  # end of a token: no word char, dot or dash follows
_START_OF_TOKEN = r"(?<![\w.-])"
_NORMALIZERS: list[tuple[re.Pattern[str], str]] = [
    # ISO-8601-ish timestamps: 2026-03-01T12:00:05Z, 2026-03-01 12:00:05,123+02:00
    (re.compile(r"\d{4}-\d{2}-\d{2}[t ]\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?(?:z|[+-]\d{2}:?\d{2})?"), " <ts> "),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), " <ts> "),          # bare dates
    (re.compile(r"\b\d{1,2}:\d{2}:\d{2}(?:[.,]\d+)?\b"), " <ts> "),  # bare times (syslog)
    # UUIDs before generic hex
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"), " <hex> "),
    # IPv4 with optional :port
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?\b"), " <ip> "),
    # IPv6 (simplified: at least three colon-separated hex groups)
    (re.compile(r"\b(?:[0-9a-f]{1,4}:){2,7}[0-9a-f]{1,4}\b"), " <ip> "),
    # Hex literals, and long hex strings with both a letter and a digit (hashes, addresses).
    # Pure digit runs are left for the <num> rule so that 1234567 and 12345678 normalize
    # the same way.
    (re.compile(r"\b0x[0-9a-f]+\b"), " <hex> "),
    (re.compile(r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{8,}\b"), " <hex> "),
    # Hostnames, heuristic 1: dotted names ending in a common TLD / internal suffix.
    # Anchored on whole tokens so Java class names like org.apache.hadoop survive.
    (re.compile(_START_OF_TOKEN + r"(?:[a-z0-9-]+\.)+(?:com|net|org|io|local|internal|lan|corp|cloud)" + _NOT_PART_OF_TOKEN), " <host> "),
    # Hostnames, heuristic 2: dash-separated names ending in a number, e.g. app-node-03.
    # Known false positives: things like "utf-8". Documented limitation.
    (re.compile(_START_OF_TOKEN + r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*-\d+[a-z0-9]*" + _NOT_PART_OF_TOKEN), " <host> "),
    # Durations: 30s, 250 ms, 5min, 2 hours
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:ns|us|ms|s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?)\b"), " <dur> "),
    # Sizes: 512MB, 4.2 GiB, 1024 bytes
    (re.compile(r"\b\d+(?:\.\d+)?\s?(?:bytes|[kmgt]i?b)\b"), " <size> "),
    # Any remaining digits, including digits glued to identifiers: blk_449049 and
    # subdir62 become "blk <num>" and "subdir <num>". No \b here on purpose: "_" is a
    # word character, so \b\d+ would never fire inside blk_449049 (found while
    # evaluating on Loghub HDFS, where every block ID became a unique rare token).
    (re.compile(r"\d+(?:\.\d+)?"), " <num> "),
]

# Tokens are a placeholder or a run of 2+ letters; "_" and digits act as separators and
# single letters (e.g. the "t" of "can't") are dropped as noise.
_TOKEN_RE = re.compile(r"<[a-z]+>|[a-z]{2,}")

# A deliberately small stop-word list. IDF already down-weights common words, but with
# a historical set of only a few dozen tickets IDF is noisy, so we drop the most
# obvious filler words outright.
STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it of on or the this that to was were with".split()
)


def normalize(text: str) -> list[str]:
    """Return the normalized token list for a log line / ticket text.

    Non-string or blank input yields an empty list (never raises).
    """
    if not isinstance(text, str):
        return []
    s = text.lower()
    for pattern, placeholder in _NORMALIZERS:
        s = pattern.sub(placeholder, s)
    return [tok for tok in _TOKEN_RE.findall(s) if tok not in STOPWORDS]


def _features(tokens: list[str], ngram_max: int) -> Counter[str]:
    """Unigrams, plus word n-grams up to ngram_max (bigrams keep a little word order)."""
    feats: Counter[str] = Counter(tokens)
    for n in range(2, ngram_max + 1):
        feats.update(" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1))
    return feats


def _has_signal(tokens: list[str]) -> bool:
    """A query made only of placeholders (e.g. '10.0.0.1 30s') carries no error signal."""
    return any(not tok.startswith("<") for tok in tokens)


# ---------------------------------------------------------------------------
# 2. Data types
# ---------------------------------------------------------------------------


class MatchResult(NamedTuple):
    """The issue's 3-tuple. Being a NamedTuple, it compares equal to a plain tuple."""

    runbook_id: str | None
    score: float
    status: str


class Candidate(NamedTuple):
    """One ranked historical ticket, as returned by TfidfMatcher.rank()."""

    ticket_id: str
    runbook_id: str
    score: float
    resolved_at: str


@dataclass(frozen=True)
class HistoricalTicket:
    ticket_id: str
    text: str
    runbook_id: str
    resolved_at: str  # ISO-8601; naive timestamps are treated as UTC


def _parse_time(value: str) -> float:
    dt = datetime.fromisoformat(value)  # Python 3.11 accepts a trailing "Z"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


# ---------------------------------------------------------------------------
# 3. TF-IDF + cosine matcher
# ---------------------------------------------------------------------------


class TfidfMatcher:
    """TF-IDF / cosine-similarity nearest-neighbour matcher.

    The vocabulary and IDF weights are fitted on the historical tickets only and are
    never updated by queries: fitting on the incoming tickets would mean training on
    the very data we are trying to evaluate (leakage).
    """

    def __init__(
        self,
        tickets: Iterable[HistoricalTicket],
        threshold: float = 0.85,
        ngram_max: int = 1,
    ) -> None:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"threshold must be in [0, 1], got {threshold}")
        if ngram_max < 1:
            raise ValueError("ngram_max must be >= 1")
        self.threshold = threshold
        self.ngram_max = ngram_max
        self.tickets: list[HistoricalTicket] = list(tickets)
        # Parsing timestamps up front means bad history data fails loudly at load
        # time, which is when a human is watching, instead of during matching.
        self._time_of = {t.ticket_id: _parse_time(t.resolved_at) for t in self.tickets}
        if len(self._time_of) != len(self.tickets):
            raise ValueError("ticket_id values must be unique")

        feats = [_features(normalize(t.text), ngram_max) for t in self.tickets]
        n_docs = len(feats)
        df: Counter[str] = Counter()
        for f in feats:
            df.update(f.keys())
        # Smoothed IDF (same formula as scikit-learn's default):
        #   idf(t) = ln((1 + N) / (1 + df(t))) + 1
        # The +1s keep it finite for unseen terms and > 0 for terms in every ticket.
        self._idf = {term: math.log((1 + n_docs) / (1 + d)) + 1.0 for term, d in df.items()}
        # Weight given to a query term never seen in history (df = 0): the maximum.
        self._unseen_idf = math.log(1 + n_docs) + 1.0
        self._vectors = [self._vectorize(f, query=False) for f in feats]

    def _vectorize(self, feats: Counter[str], query: bool) -> dict[str, float]:
        vec: dict[str, float] = {}
        for term, count in feats.items():
            idf = self._idf.get(term)
            if idf is None:
                if not query:
                    continue
                # Design choice: unseen query terms still count toward the query's
                # length (norm). Dropping them (as many libraries do) would let a
                # long, mostly-novel log score 1.0 against a ticket that shares one
                # word. Keeping them lowers the score when the query is mostly new.
                idf = self._unseen_idf
            # Sublinear TF: a word repeated 10 times is not 10x more important.
            vec[term] = (1.0 + math.log(count)) * idf
        norm = math.sqrt(sum(w * w for w in vec.values()))
        return {t: w / norm for t, w in vec.items()} if norm else {}

    def _score_all(self, text: str) -> list[Candidate]:
        tokens = normalize(text)
        if not self.tickets or not tokens or not _has_signal(tokens):
            return []
        q = self._vectorize(_features(tokens, self.ngram_max), query=True)
        cands = []
        for ticket, vec in zip(self.tickets, self._vectors):
            # Sparse dot product: iterate over the smaller vector.
            small, big = (q, vec) if len(q) <= len(vec) else (vec, q)
            score = round(sum(w * big.get(t, 0.0) for t, w in small.items()), SCORE_DECIMALS)
            if score > 0.0:
                cands.append(Candidate(ticket.ticket_id, ticket.runbook_id, score, ticket.resolved_at))
        return cands

    def _sort_key(self, cand: Candidate, time: float) -> tuple:
        # Deterministic tie-break from issue #1: highest score, then most recently
        # resolved, then runbook_id ascending. ticket_id is a final key so that the
        # order is total even for exact duplicates.
        return (-cand.score, -time, cand.runbook_id, cand.ticket_id)

    def rank(self, text: str, k: int = 5, distinct_runbooks: bool = True) -> list[Candidate]:
        """Top-k historical tickets, best first. Ignores the threshold.

        With distinct_runbooks=True (default) only the best ticket per runbook is
        kept, so an operator sees k *different* suggestions rather than k copies of
        the same fix.
        """
        if k <= 0:
            return []
        cands = sorted(self._score_all(text), key=lambda c: self._sort_key(c, self._time_of[c.ticket_id]))
        if distinct_runbooks:
            seen: set[str] = set()
            unique = []
            for c in cands:
                if c.runbook_id not in seen:
                    seen.add(c.runbook_id)
                    unique.append(c)
            cands = unique
        return cands[:k]

    def match(self, text: str, threshold: float | None = None) -> MatchResult:
        """Apply the fail-closed confidence gate to the single best candidate."""
        thr = self.threshold if threshold is None else threshold
        best = self.rank(text, k=1)
        if not best:
            return MatchResult(None, 0.0, NO_CANDIDATES)
        top = best[0]
        if top.score >= thr:
            return MatchResult(top.runbook_id, top.score, MATCHED)
        return MatchResult(None, top.score, BELOW_THRESHOLD)


# ---------------------------------------------------------------------------
# 4. Loading config and data
# ---------------------------------------------------------------------------

_THRESHOLD_RE = re.compile(r"^\s*min_confidence_threshold:\s*([0-9]*\.?[0-9]+)\s*(?:#.*)?$", re.MULTILINE)


def load_threshold(path: str | Path = DEFAULT_CONTRACT_PATH) -> float:
    """Read governance.min_confidence_threshold from a runbook contract.

    The standard library has no YAML parser, so this reads just this one scalar
    key with a regex (the CI workflow checks the contract the same way). It does not
    understand YAML anchors, quoting, or multiple documents.
    """
    text = Path(path).read_text(encoding="utf-8")
    found = _THRESHOLD_RE.findall(text)
    if len(found) != 1:
        raise ValueError(f"expected exactly one min_confidence_threshold in {path}, found {len(found)}")
    value = float(found[0])
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"min_confidence_threshold must be in [0, 1], got {value}")
    return value


def load_tickets(path: str | Path = DEFAULT_HISTORY_PATH) -> list[HistoricalTicket]:
    """Load historical tickets from JSON: either a list, or {"tickets": [...]}."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = raw["tickets"] if isinstance(raw, dict) else raw
    return [
        HistoricalTicket(
            ticket_id=str(r["ticket_id"]),
            text=str(r["text"]),
            runbook_id=str(r["runbook_id"]),
            resolved_at=str(r["resolved_at"]),
        )
        for r in rows
    ]


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print('usage: python matcher.py "<log line or ticket text>"', file=sys.stderr)
        return 2
    matcher = TfidfMatcher(load_tickets(), threshold=load_threshold())
    print(f"threshold (from runbook-contract.yaml): {matcher.threshold}")
    print(f"normalized tokens: {normalize(argv[0])}")
    for c in matcher.rank(argv[0], k=3):
        print(f"  {c.score:.3f}  {c.runbook_id}  (similar to {c.ticket_id}, resolved {c.resolved_at})")
    print(matcher.match(argv[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
