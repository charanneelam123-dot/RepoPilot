# Contributing to RepoPilot

For a first change, try the evidence checker. It uses only Python's standard library. Run these commands from the repository root with Python 3.12.

~~~sh
python -m bench.audit_replay
python -m bench.audit_replay --case scrapy/1
~~~

For tests, activate a fresh virtual environment, then run

~~~sh
python -m pip install -r requirements.txt
python -m pytest -q tests/test_audit_replay.py
python -m pytest -q
~~~

CI builds the Docker image and enables the container tests. You can run those locally with the [test instructions](README.md#tests-and-mcp).

## Useful starting points

- Add a regression test for a malformed record. Change a copy in memory and leave the published evidence untouched.
- Improve the keyboard experience of the repair desk. Include the browser, steps and expected focus order.
- Report setup problems with your OS, Python version and the first failing command.

## Before opening a pull request

Keep each change focused. Explain the original behavior, the proposed change and how you tested it. List any checks you skipped. For benchmark changes, link the complete run and list exclusions. Keep original test IDs, failing baselines and maintainer controls intact.

Use public examples. Remove tokens, private code, personal details and local paths from logs. Do not run untrusted projects on your host or post credentials in an issue.
