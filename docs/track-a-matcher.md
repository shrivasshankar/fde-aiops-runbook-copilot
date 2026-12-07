# Track A: Log Similarity Matcher

`matcher.py` suggests a runbook for a new incident by finding the most similar *resolved*
historical ticket. If nothing is similar enough, it suggests nothing. `evaluate_matcher.py`
measures how well that works at each confidence threshold.

Standard library only, Python 3.11+ (same as CI). `pytest` is needed only for the tests.

## Run it

```bash
python matcher.py "heap usage 98% on app-node-07, worker thread pool exhausted"
```

This prints the normalized tokens, the top 3 runbooks with scores, and the gated result. It
uses the **synthetic** tickets in `data/historical_tickets.json` and the threshold in
`runbook-contract.yaml`.

```python
from matcher import TfidfMatcher, load_tickets, load_threshold

m = TfidfMatcher(load_tickets(), threshold=load_threshold())
m.match("No space left on device, /var/log 100%")  # -> MatchResult(runbook_id, score, status)
m.rank("No space left on device", k=3)              # -> top-3 Candidates, distinct runbooks
```

`match()` returns one of three outcomes and never raises on bad input:

| Result | Meaning |
| :--- | :--- |
| `(runbook_id, score, "MATCHED")` | best score ≥ threshold |
| `(None, score, "BELOW_THRESHOLD")` | something similar exists, but not similar enough |
| `(None, 0.0, "NO_CANDIDATES")` | nothing comparable: blank, non-string or placeholder-only input, empty history, or no shared words |

Tests:

```bash
python -m pip install pytest
python -m pytest -q
```

## How it works (and why)

1. **Normalize.** Lowercase the text and replace volatile values with placeholders: `<ts>`,
   `<ip>`, `<dur>`, `<size>`, `<hex>`, `<host>` and `<num>`. That way, `timeout after 30s on
   10.0.0.5` and `timeout after 45s on 10.0.0.9` become identical.
2. **TF-IDF.** Weight each word by how rare it is in the history. The weights are fitted on
   the history only and never on the tickets being matched; fitting on those would mean
   training on the data being evaluated.
3. **Cosine similarity.** The score is in [0, 1]. Query words never seen in history still
   count toward the query's length, so a mostly novel log can't score 1.0 by sharing one word.
4. **Deterministic tie-break.** Highest score, then most recent `resolved_at`, then
   `runbook_id`. Scores are rounded to 6 decimals first, so floating-point noise can't
   override this rule.

**The score is a similarity, not a probability.** A threshold of 0.85 does not mean "85%
likely correct". The evaluation below measures what each threshold actually buys.

## Evaluate it

```bash
python evaluate_matcher.py --dataset synthetic         # smoke test, hand-written data
python scripts/fetch_loghub.py                         # ~1.7 MB, git-ignored, see data/README.md
python evaluate_matcher.py --dataset loghub --csv-dir results
python evaluate_matcher.py --dataset loghub --ngram-max 2   # unigrams + bigrams
```

**Split.** Examples are sorted by time (Loghub: line order). The oldest 70% become history and
the newest 30% are the test set. A random split would leak future near-duplicates into history.

**Scope.** A test item is *in scope* if its label appears in history. Out-of-scope items have
no correct answer, so the only right move is to abstain.

**Metrics** at each threshold:
- precision = correct ÷ suggestions
- recall = correct ÷ in-scope items
- coverage = suggestions ÷ all items
- false suggestions on out-of-scope items

Issue #1 asks for a recall variant that leaves `NO_CANDIDATES` rows out of the denominator.
That variant can only be higher, so both are reported. In every run below they came out equal,
because no in-scope item had zero candidates.

## Results (measured 2026-12-06, unigrams, Loghub commit `dd61d09`)

Full output: `results/loghub_ngram1.md` and `results/loghub_ngram2.md`; CSVs in `results/`.

**Proxy task warning:** Loghub has no runbooks. Each line's label is its log *template*
(`EventId`), so this measures "does the matcher group lines with the same structure?", not
"does it pick the right fix?".

| System | history / test lines | distinct test lines (normalized) | test lines exactly repeating history | out-of-scope test lines | majority-class baseline precision |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Linux | 1400 / 600 | 115 | 60.8% | 116 | 57.0% |
| OpenSSH | 1400 / 600 | 42 | 99.3% | 1 | 28.2% |
| Apache | 1400 / 600 | 6 | 100.0% | 0 | 41.0% |
| Zookeeper | 1400 / 600 | 37 | 97.7% | 12 | 16.2% |
| HDFS | 1400 / 600 | 14 | 99.0% | 3 | 17.3% |

**All test lines** (precision / recall / coverage)

| System | no gate | 0.50 | 0.75 | 0.85 (contract) | 0.95 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Linux | 87.1% / 100.0% / 92.7% | 98.6% / 88.4% / 72.3% | 100.0% / 88.4% / 71.3% | 100.0% / 88.4% / 71.3% | 100.0% / 75.4% / 60.8% |
| OpenSSH | 99.8% / 100.0% / 100.0% | 100.0% / 99.8% / 99.7% | 100.0% / 99.5% / 99.3% | 100.0% / 99.5% / 99.3% | 100.0% / 99.5% / 99.3% |
| Apache | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% |
| Zookeeper | 98.2% / 100.0% / 99.8% | 99.5% / 99.7% / 98.2% | 99.5% / 99.7% / 98.2% | 99.7% / 99.7% / 98.0% | 100.0% / 99.7% / 97.7% |
| HDFS | 99.5% / 100.0% / 100.0% | 99.5% / 100.0% / 100.0% | 99.7% / 100.0% / 99.8% | 100.0% / 99.7% / 99.2% | 100.0% / 99.5% / 99.0% |

**Deduplicated test lines** (one per distinct normalized text; precision / recall / coverage)

| System | no gate | 0.50 | 0.75 | 0.85 (contract) | 0.95 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Linux | 24.7% / 100.0% / 77.4% | 76.9% / 90.9% / 22.6% | 100.0% / 90.9% / 17.4% | 100.0% / 90.9% / 17.4% | 100.0% / 86.4% / 16.5% |
| OpenSSH | 97.6% / 100.0% / 100.0% | 100.0% / 97.6% / 95.2% | 100.0% / 92.7% / 90.5% | 100.0% / 92.7% / 90.5% | 100.0% / 92.7% / 90.5% |
| Apache | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% | 100.0% / 100.0% / 100.0% |
| Zookeeper | 75.0% / 100.0% / 97.3% | 89.3% / 92.6% / 75.7% | 89.3% / 92.6% / 75.7% | 92.6% / 92.6% / 73.0% | 100.0% / 92.6% / 67.6% |
| HDFS | 85.7% / 100.0% / 100.0% | 85.7% / 100.0% / 100.0% | 92.3% / 100.0% / 92.9% | 100.0% / 91.7% / 78.6% | 100.0% / 83.3% / 71.4% |

### What these results show

- **The gate does its job on novel incidents.** Linux has 116 out-of-scope test lines (93
  distinct new event types). With no gate the matcher wrongly suggests something for 72 of
  them; at 0.85 it suggests nothing for any of them. Zookeeper drops from 11 to 2 false
  suggestions out of 12.
- **Precision is bought with coverage.** On deduplicated Linux, raising the threshold from
  "none" to 0.75 lifts precision from 24.7% to 100%, while coverage falls from 77.4% to 17.4%.
- **Bigrams did not help.** At 0.85 they were equal or worse on every system; Linux recall on
  all lines fell from 88.4% to 75.4% (`results/loghub_ngram2.md`).

### What these results do NOT show

- **They are not runbook accuracy.** Template retrieval is easier than mapping a real ticket to
  a fix. Loghub's template labels are also derived from the text's own structure, which a
  token-based matcher shares, so this favours the method.
- **The near-perfect rows mostly measure repetition.** 97–100% of OpenSSH, Apache, Zookeeper
  and HDFS test lines are exact normalized repeats of a history line. The deduplicated
  tables are more informative, but they are small (6–115 items), so one item can move a
  number by several points.
- **They are not tuned on held-out data.** I changed the normalizer *after* seeing HDFS test
  errors: block IDs like `blk_449…` were surviving as unique tokens. Before the fix, HDFS
  recall at 0.85 was 42.5% (all lines) and 7.8% (deduplicated); after it, 99.7% and 91.7%.
  The pre-fix results are kept in `results/v1_before_digit_fix/`. The fix is generic (digits
  inside identifiers are volatile), but a clean claim would need a system or time period that
  was never looked at.
- **They say nothing about ROI.** Minutes saved, review drag and 72-hour stability are outcomes
  of real tickets. A matcher cannot produce them, so `evaluate_shadow_mode.py` is unchanged.
- **The synthetic smoke test is not evidence.** `--dataset synthetic` has 8 test tickets that I
  wrote myself. At 0.85 it makes 0 suggestions; at 0.50 it makes 4 of 8, all correct. It
  proves the plumbing, not the method. Two hand-written paraphrases of synthetic tickets
  ranked the right runbook first but scored only 0.59 and 0.71, so on short, reworded ticket
  text 0.85 may be too strict. That needs
  real ticket data to settle.

## Known limitations

- The hostname detection is heuristic: dotted names ending in a common TLD, or names like
  `app-node-03`. It misses other names and turns some non-hostnames into `<host>` (for example
  `utf-8`, `part-00992`).
- Splitting on digits loses tokens like `x509` → `x <num>`.
- The threshold is read from the one contract in the repo (RB-104) and applied to every
  runbook. Per-runbook thresholds would need one contract per runbook.
- `load_threshold()` reads one YAML key with a regex, not a real YAML parser.
- Nearest-neighbour matching scales linearly with history size. That is fine for thousands of
  tickets, not for millions.
