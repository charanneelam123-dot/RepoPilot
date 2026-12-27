# Why four green results stayed out of my repair score

I could get a passing test result without showing that a patch fixed anything. That happened in two different ways during a 105-bug replay. Both changed how I report the result.

## A test that never went red

For `scrapy/7` and `sanic/2`, the selected tests passed on the original checkout. The historical bug might still exist under different conditions. In this environment, I had no failure to compare against. Both cases stayed in the denominator.

## A failure before test collection

For `youtube-dl/39` and `youtube-dl/42`, an import failed before pytest collected any tests. The patches restored imports, and the same tests passed as on the maintainer versions. That tells me something useful about the patch. It still leaves the original test ID list empty.

You can see the difference in the published records with Python 3.12. Run these commands at the repository root.

~~~sh
python -m bench.audit_replay --case scrapy/7
python -m bench.audit_replay --case youtube-dl/42
python -m bench.audit_replay --case scrapy/1
~~~

Compare `base`, `baseline_ids`, `control_ids` and the final attempt. In [Scrapy case 1](CASE_STUDY.md), the original failed and the same named test passed on both the maintainer and AI versions.

## What the number measures

The first three rounds verified 80 cases. Model retries and manual work on the test environments brought that to **101 of 105** in [one Docker replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/51064166750). That covers 215 matched test IDs. The replay used saved proposals, and the score applies only to the named tests. It cannot establish first-attempt performance on unseen repositories.

I keep the [manifest](bench/fresh.json) beside the [case evidence](docs/assets/fresh.json) so readers can check the arithmetic. The [checker](bench/audit_replay.py) validates the recorded outcomes and IDs. It cannot authenticate the logs or prove that a patch handles every input.
