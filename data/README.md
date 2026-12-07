# Data

## `historical_tickets.json` (SYNTHETIC)

**These 28 tickets are synthetic.** They were written by hand for Track A's smoke tests and
demos. They are not real incidents, and no metric computed on them says anything about
real-world accuracy.

- **Privacy:** IP addresses come from the RFC 5737 documentation ranges (`192.0.2.0/24`,
  `198.51.100.0/24`, `203.0.113.0/24`). Domains are `example.com`, and hostnames are made up.
- **Runbooks:** upstream defines only `RB-104` (`runbook-contract.yaml`, worker thread flush /
  heap reclamation). `evaluate_shadow_mode.py` mentions `RB-108`, `RB-112` and `RB-115` without
  describing them. The themes used here are invented:

  | Runbook | Theme used in this synthetic set |
  | :--- | :--- |
  | RB-104 | Worker thread pool exhausted / Java heap (matches the upstream contract) |
  | RB-108 | Database connection pool exhausted |
  | RB-112 | Disk full on `/var/log` |
  | RB-115 | Expired TLS certificate |
  | RB-120 | Kubernetes pod CrashLoopBackOff / OOMKilled |
  | RB-130 | DNS resolution failure (appears only late in time) |
  | RB-140 | Kafka consumer lag (appears once, last) |

- **Format:** `{"_synthetic": true, "_note": ..., "tickets": [{ticket_id, resolved_at (ISO-8601), runbook_id, text}]}`.
  `matcher.load_tickets()` also accepts a bare list.
- **Bias warning:** the same person wrote the tickets and the matcher. The wording is
  probably more consistent than real tickets, which makes matching easier than it would be
  in practice.

## `external/` (downloaded, git-ignored, never committed)

`scripts/fetch_loghub.py` downloads a few of the
[Loghub](https://github.com/logpai/loghub) 2k-line *structured* samples into
`data/external/loghub/`. Each log line comes with a template label (`EventId`).
`evaluate_matcher.py` uses these samples for the non-synthetic evaluation.

Why they are not committed:

1. **License:** Loghub's terms are "freely available for research or academic work", with
   attribution to the Loghub repository and its paper. That is not an open-source license, so
   the data cannot be relicensed under this repo's MIT license.
2. **Privacy:** Loghub states that its logs are "NOT sanitized, anonymized or modified". Some
   samples (for example OpenSSH) contain IP addresses and usernames. Committing them would
   contradict this repo's `pii_exposure: false` guardrail.

Citation: Jieming Zhu, Shilin He, Pinjia He, Jinyang Liu, Michael R. Lyu. *Loghub: A Large
Collection of System Log Datasets for AI-driven Log Analytics.* ISSRE 2023.
Repository: https://github.com/logpai/loghub
