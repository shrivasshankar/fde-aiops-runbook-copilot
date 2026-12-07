# Loghub 2k structured samples (https://github.com/logpai/loghub; research/academic use)
# Proxy task: retrieve the log TEMPLATE (EventId) of a new line, not a runbook.

## loghub Linux  (method=embedding (minishlab/potion-base-8M), time split 70% history / 30% test)

- history: 1400 items, 25 distinct labels
- test: 600 items (484 in scope, 116 out of scope); 115 distinct after normalization
- test items that exactly repeat a history item after normalization:  60.8%
- majority-class baseline (always 'Linux:E29'): precision  57.0% at 100% coverage

### all test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 600/600 | 100.0% |  79.0% |  97.9% |  97.9% | 116 |
| 0.50 | 545/600 |  90.8% |  87.0% |  97.9% |  97.9% | 61 |
| 0.55 | 535/600 |  89.2% |  88.6% |  97.9% |  97.9% | 51 |
| 0.60 | 527/600 |  87.8% |  89.9% |  97.9% |  97.9% | 43 |
| 0.65 | 518/600 |  86.3% |  91.5% |  97.9% |  97.9% | 34 |
| 0.70 | 507/600 |  84.5% |  93.5% |  97.9% |  97.9% | 23 |
| 0.75 | 498/600 |  83.0% |  95.2% |  97.9% |  97.9% | 14 |
| 0.80 | 488/600 |  81.3% |  97.1% |  97.9% |  97.9% | 4 |
| 0.85 | 485/600 |  80.8% |  97.7% |  97.9% |  97.9% | 1 |
| 0.90 | 484/600 |  80.7% |  97.9% |  97.9% |  97.9% | 0 |
| 0.95 | 438/600 |  73.0% |  97.7% |  88.4% |  88.4% | 0 |

### deduplicated test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 115/115 | 100.0% |  18.3% |  95.5% |  95.5% | 93 |
| 0.50 | 79/115 |  68.7% |  26.6% |  95.5% |  95.5% | 57 |
| 0.55 | 70/115 |  60.9% |  30.0% |  95.5% |  95.5% | 48 |
| 0.60 | 62/115 |  53.9% |  33.9% |  95.5% |  95.5% | 40 |
| 0.65 | 53/115 |  46.1% |  39.6% |  95.5% |  95.5% | 31 |
| 0.70 | 42/115 |  36.5% |  50.0% |  95.5% |  95.5% | 20 |
| 0.75 | 33/115 |  28.7% |  63.6% |  95.5% |  95.5% | 11 |
| 0.80 | 26/115 |  22.6% |  80.8% |  95.5% |  95.5% | 4 |
| 0.85 | 23/115 |  20.0% |  91.3% |  95.5% |  95.5% | 1 |
| 0.90 | 22/115 |  19.1% |  95.5% |  95.5% |  95.5% | 0 |
| 0.95 | 21/115 |  18.3% |  95.2% |  90.9% |  90.9% | 0 |


## loghub OpenSSH  (method=embedding (minishlab/potion-base-8M), time split 70% history / 30% test)

- history: 1400 items, 26 distinct labels
- test: 600 items (599 in scope, 1 out of scope); 42 distinct after normalization
- test items that exactly repeat a history item after normalization:  99.3%
- majority-class baseline (always 'OpenSSH:E24'): precision  28.2% at 100% coverage

### all test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 600/600 | 100.0% |  99.8% | 100.0% | 100.0% | 1 |
| 0.50 | 600/600 | 100.0% |  99.8% | 100.0% | 100.0% | 1 |
| 0.55 | 600/600 | 100.0% |  99.8% | 100.0% | 100.0% | 1 |
| 0.60 | 599/600 |  99.8% | 100.0% | 100.0% | 100.0% | 0 |
| 0.65 | 599/600 |  99.8% | 100.0% | 100.0% | 100.0% | 0 |
| 0.70 | 599/600 |  99.8% | 100.0% | 100.0% | 100.0% | 0 |
| 0.75 | 599/600 |  99.8% | 100.0% | 100.0% | 100.0% | 0 |
| 0.80 | 599/600 |  99.8% | 100.0% | 100.0% | 100.0% | 0 |
| 0.85 | 598/600 |  99.7% | 100.0% |  99.8% |  99.8% | 0 |
| 0.90 | 598/600 |  99.7% | 100.0% |  99.8% |  99.8% | 0 |
| 0.95 | 597/600 |  99.5% | 100.0% |  99.7% |  99.7% | 0 |

### deduplicated test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 42/42 | 100.0% |  97.6% | 100.0% | 100.0% | 1 |
| 0.50 | 42/42 | 100.0% |  97.6% | 100.0% | 100.0% | 1 |
| 0.55 | 42/42 | 100.0% |  97.6% | 100.0% | 100.0% | 1 |
| 0.60 | 41/42 |  97.6% | 100.0% | 100.0% | 100.0% | 0 |
| 0.65 | 41/42 |  97.6% | 100.0% | 100.0% | 100.0% | 0 |
| 0.70 | 41/42 |  97.6% | 100.0% | 100.0% | 100.0% | 0 |
| 0.75 | 41/42 |  97.6% | 100.0% | 100.0% | 100.0% | 0 |
| 0.80 | 41/42 |  97.6% | 100.0% | 100.0% | 100.0% | 0 |
| 0.85 | 40/42 |  95.2% | 100.0% |  97.6% |  97.6% | 0 |
| 0.90 | 40/42 |  95.2% | 100.0% |  97.6% |  97.6% | 0 |
| 0.95 | 39/42 |  92.9% | 100.0% |  95.1% |  95.1% | 0 |


## loghub Apache  (method=embedding (minishlab/potion-base-8M), time split 70% history / 30% test)

- history: 1400 items, 6 distinct labels
- test: 600 items (600 in scope, 0 out of scope); 6 distinct after normalization
- test items that exactly repeat a history item after normalization: 100.0%
- majority-class baseline (always 'Apache:E1'): precision  41.0% at 100% coverage

### all test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.50 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.55 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.60 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.65 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.70 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.75 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.80 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.85 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.90 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.95 | 600/600 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |

### deduplicated test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.50 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.55 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.60 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.65 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.70 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.75 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.80 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.85 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.90 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| 0.95 | 6/6 | 100.0% | 100.0% | 100.0% | 100.0% | 0 |


## loghub Zookeeper  (method=embedding (minishlab/potion-base-8M), time split 70% history / 30% test)

- history: 1400 items, 40 distinct labels
- test: 600 items (588 in scope, 12 out of scope); 37 distinct after normalization
- test items that exactly repeat a history item after normalization:  97.7%
- majority-class baseline (always 'Zookeeper:E24'): precision  16.2% at 100% coverage

### all test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 600/600 | 100.0% |  98.0% | 100.0% | 100.0% | 12 |
| 0.50 | 598/600 |  99.7% |  98.3% | 100.0% | 100.0% | 10 |
| 0.55 | 596/600 |  99.3% |  98.5% |  99.8% |  99.8% | 9 |
| 0.60 | 595/600 |  99.2% |  98.7% |  99.8% |  99.8% | 8 |
| 0.65 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.70 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.75 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.80 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.85 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.90 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |
| 0.95 | 589/600 |  98.2% |  99.5% |  99.7% |  99.7% | 3 |

### deduplicated test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 37/37 | 100.0% |  73.0% | 100.0% | 100.0% | 10 |
| 0.50 | 35/37 |  94.6% |  77.1% | 100.0% | 100.0% | 8 |
| 0.55 | 33/37 |  89.2% |  78.8% |  96.3% |  96.3% | 7 |
| 0.60 | 32/37 |  86.5% |  81.2% |  96.3% |  96.3% | 6 |
| 0.65 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.70 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.75 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.80 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.85 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.90 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |
| 0.95 | 28/37 |  75.7% |  89.3% |  92.6% |  92.6% | 3 |


## loghub HDFS  (method=embedding (minishlab/potion-base-8M), time split 70% history / 30% test)

- history: 1400 items, 12 distinct labels
- test: 600 items (597 in scope, 3 out of scope); 14 distinct after normalization
- test items that exactly repeat a history item after normalization:  99.0%
- majority-class baseline (always 'HDFS:E6'): precision  17.3% at 100% coverage

### all test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.50 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.55 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.60 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.65 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.70 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.75 | 600/600 | 100.0% |  99.0% |  99.5% |  99.5% | 3 |
| 0.80 | 598/600 |  99.7% |  99.3% |  99.5% |  99.5% | 3 |
| 0.85 | 597/600 |  99.5% |  99.5% |  99.5% |  99.5% | 3 |
| 0.90 | 596/600 |  99.3% |  99.7% |  99.5% |  99.5% | 2 |
| 0.95 | 594/600 |  99.0% | 100.0% |  99.5% |  99.5% | 0 |

### deduplicated test items

| threshold | suggested | coverage | precision | recall | recall (excl. NO_CAND) | false sugg. on out-of-scope |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.50 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.55 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.60 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.65 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.70 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.75 | 14/14 | 100.0% |  71.4% |  83.3% |  83.3% | 2 |
| 0.80 | 13/14 |  92.9% |  76.9% |  83.3% |  83.3% | 2 |
| 0.85 | 12/14 |  85.7% |  83.3% |  83.3% |  83.3% | 2 |
| 0.90 | 11/14 |  78.6% |  90.9% |  83.3% |  83.3% | 1 |
| 0.95 | 10/14 |  71.4% | 100.0% |  83.3% |  83.3% | 0 |

