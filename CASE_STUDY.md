# A Scrapy bug that failed before the test ran

The first failure in [Scrapy case 1](bench/fresh.json) came from the test runner. The manifest listed both a private helper, `_get_spiderargs`, and a regression test, `test_process_spider_output`. Pytest tried to collect both as tests. Even the maintainer’s version failed that check, so the run could tell us nothing about the proposed repair.

## Separating a broken test setup from a broken program

The [runner](bench/history.py) now invokes the helper with unittest and collects the named regression separately with pytest. A helper error blocks an otherwise passing result. It cannot earn credit as a failing regression. [Three small tests](tests/test_trial_boot.py) exercise these combinations.

With the runner working, the original code failed in the spider’s setup. A missing domain reached a regular expression that expected a string. The agent selected `scrapy/spidermiddlewares/offsite.py` and proposed this change.

```diff
-            if url_pattern.match(domain):
+            if domain is not None and url_pattern.match(domain):
```

Python skips the second check when the domain is missing. The [recorded proposal](bench/newset-7.jsonl) contains the exact edit.

## What the replay proved

```mermaid
flowchart TD
    A[Same regression test in Docker] --> B[Original revision]
    A --> C[Maintainer revision]
    A --> D[Original plus AI patch]
    B --> E[Failed]
    C --> F[Passed]
    D --> G[Passed]
    E --> H{Test IDs match?}
    F --> H
    G --> H
    H -->|Yes| I[Verified for this regression]
    H -->|No| J[Withhold credit]
```

In the [recorded replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/51064166750), all three versions ran the same test ID. Search for `scrapy/1` in the [case evidence](docs/assets/fresh.json) to compare the IDs and see the environment.

This result covers one named regression. The team maintaining Scrapy would still need to review how the code handles other invalid domains. The benchmark involved manual work on the runner and model retries. No pull request was sent to Scrapy as part of this replay.
