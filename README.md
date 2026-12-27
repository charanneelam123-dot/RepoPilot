# RepoPilot

[![Repair checks](https://github.com/charanneelam123-dot/RepoPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/charanneelam123-dot/RepoPilot/actions/workflows/ci.yml)

[Try the interactive demo](https://charanneelam123-dot.github.io/RepoPilot/) | [Watch the walkthrough](https://charanneelam123-dot.github.io/RepoPilot/walkthrough.mp4) | [Benchmark history](BENCHMARK.md) | [Architecture](ARCHITECTURE.md)

[![101 verified repairs from 105 cases across 12 projects](docs/assets/replay.svg)](https://charanneelam123-dot.github.io/RepoPilot/#results)

Give RepoPilot a public GitHub issue URL, or a repository URL and a reproducible Python bug. It runs the original tests first. If they fail, a local language model proposes edits. You can inspect the diff, compare test output and decide whether to open a draft pull request.

**[Follow a real Scrapy repair](CASE_STUDY.md)** · [Inspect the 105 cases](https://charanneelam123-dot.github.io/RepoPilot/#results)

## Check the results without Docker

From the repository root, run the following with Python 3.12. No installation or model account is needed.

~~~sh
python -m bench.audit_replay
python -m bench.audit_replay --case scrapy/1
~~~

The checker reads saved evidence and compares test IDs. It does not run the original repositories. [Why four cases stayed out of the score](EVIDENCE.md) · [Contribute](CONTRIBUTING.md) · [Report a bug](https://github.com/charanneelam123-dot/RepoPilot/issues/new/choose)

## Latest benchmark · 12 Python projects

The benchmark uses recorded model patches and pinned test environments. The browser demo illustrates the workflow. Run the local service to investigate your own issue.

**101/105 (96.2%) passed strict verification.** Across those 101 cases, the same 215 test IDs ran on the failing originals, passing maintainer controls and passing AI patches. Two additional repairs restored imports. They receive no strict credit because the original tests could not be collected.

[Final Docker run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/51064166750) · [Case evidence](docs/assets/fresh.json) · [Fixed manifest](bench/fresh.json)

| Outcome | Cases |
| --- | --- |
| Already passed before repair | sanic/2, scrapy/7 |
| Import recovered | youtube-dl/39, youtube-dl/42 |

The [earlier run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50784680639) scored 98/105. Isolating legacy pytest plugins and running explicit unittest helpers alongside named tests let us reproduce two previously blocked bugs. RepoPilot then generated patches for both. Some baseline results vary between runs. The score above uses a single replay and keeps all 105 cases in the denominator.

The initial three-round evaluation scored [80/105](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50773969238). The final result includes subsequent environment work and model retries. GPT-6.3 Astra selected files and generated edits using repository search, public tests and failure logs. No per-bug repair rules supplied patches. People updated the harness and restarted interrupted runs. The cases were new to this evaluation, with unknown training exposure. These results cover the named tests only.

## Earlier benchmark · second set of 105 bugs

[Docker run 50714255008](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50714255008) · [Case evidence](docs/assets/followup.json) · [Frozen manifest](bench/holdout.json)

**100/105 (95.24%)** failed before repair and passed afterward with identical test IDs. Tornado/3 and Scrapy/24 reproduced in historical environments and passed with [model-generated patches](bench/held-9.jsonl). The [previous replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50714203863) also verified 100 cases.

Five cases remain outside the strict score. YouTube-dl/38, YouTube-dl/40 and Scrapy/33 failed during import before tests could run. Their patched versions passed the same tests as the maintainer controls. Black/21 and Scrapy/11 already passed on the original code under both Python 3.8.20 and 3.8.3.

The first frozen evaluation produced 80/105. Later rounds used corrected dependencies and fixtures, more model retries and coordinated multi-file edits. Humans adjusted the harness and restarted runs. The model selected files and generated patches without rule-based fixes. This is development on a previously held-out set, not an untouched first-pass score. Training exposure is unknown.


## Original benchmark · first set of 105 bugs

**105/105 named regression cases passed after repository search, without repair rules.** GPT-6.3 Astra selected the files and generated the edits. The [first run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50494081322) passed 103. Two model revisions passed in the [full Docker replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50570549988).

The first proposals matched the maintainer file in 102 cases. Final passing edits matched it in 103. The agent receives a regression excerpt and failure output, which can include paths. These are known single-hunk Python cases. Full suites and unseen issues remain unmeasured.

[Review the edits](https://charanneelam123-dot.github.io/RepoPilot/desk.html#trialPanel) | [Method and limits](BENCHMARK.md#repository-discovery)

For a separate live loop, run `python -m bench.autopilot /path/to/public-checkout "Describe the bug" tests/test_module.py::test_name` from RepoPilot. This requires a signed-in Codex CLI and a compatible Docker image tagged `history` with the project's dependencies. Use public, non-sensitive inputs only. Selected files and logs go to the model. The command runs a baseline and up to three model repairs in a temporary copy and prints a JSON report. It leaves the checkout unchanged.

### Separate syntax-tree comparison

**Qwen2.5-Coder 14B matched 19 of 105 fixes unaided and 20 with repair rules.** The previous best was 10. Median generation time rose to 64.7 seconds on CPU. These are full-file syntax-tree comparisons given the faulty lines and a regression excerpt. The benchmark does not exercise the entire issue-to-PR workflow.

With the faulty lines already identified, Qwen 3B matched 2 maintainer patches in the original run, 6 with failing tests and retries, and 9 with additional rules. Median latency rose from 2.75 to 6.11 seconds. The rule-assisted version passed five of seven isolated Docker probes, falling to four with extra edge cases. [Inspect the paired results and limitations](BENCHMARK.md).

I ran Qwen2.5-Coder 7B on all 105 cases. It matched 7 fixes by itself and 9 with rules. Replaying 3B when both 7B attempts failed validation brought that to 10/105 with rules. The extra match cost more than double the median model time compared with 3B. These are syntax-tree matches on localized edits.

## Run locally

To try the larger model, run `ollama pull qwen2.5-coder:14b` and select it in the local repair form. The server still defaults to 3B. The fallback is a benchmark experiment.

Use Python 3.12, Docker with Linux containers and Ollama. From the repository root, activate a fresh virtual environment, then run

~~~sh
python -m pip install -r requirements.txt
docker build -t repopilot-tests:1 .
ollama pull qwen2.5-coder:3b
python -m uvicorn pilot.api:app --host 127.0.0.1 --port 8000
~~~

Open [the repair desk](http://127.0.0.1:8000) or [API docs](http://127.0.0.1:8000/docs). Keep Ollama running on loopback port 11434. Override the installed model with REPOPILOT_MODEL. The API expects X-Pilot set to local on POST /runs. Keep this single-user app on loopback.

## What happens on a run

1. Fetch a snapshot of the default branch pinned to its commit SHA. Only Python files enter the test container. The loader limits compressed size to 8 MB, expanded size to 20 MB and individual Python files to 512 KB.
2. Run pytest in a fresh non-root container with networking disabled, a read-only root filesystem, temporary scratch storage, no host mounts, one CPU, 512 MB memory and a 60-second timeout.
3. Rank paths and imported modules using the issue and failure log. Pass excerpts from up to eight files to Ollama. LangGraph allows up to four patch proposals against the original snapshot. Each unique valid patch runs in a fresh Docker container. RepoPilot compares pytest outcomes by test ID and sends the latest failed diff, remaining failures, repaired tests, regressions and traceback excerpts back to the model. Repeated diffs consume budget without running again. Incomplete logs and abnormal test exits stop verification. Only a clean run with the same test IDs reaches human review.

   The historical 105-case leaderboard measures localized edits. It does not measure this interactive retry loop. The Docker integration test uses scripted model responses so the failure and recovery are reproducible.
4. Reject ambiguous replacements, syntax errors and edits to recognized test paths. Re-run pytest on the changed snapshot. Only an originally failing run followed by the same reported test IDs all passing reaches review.
5. Download the JSON report. It contains the issue, commit, dependency map, diagnosis when available, patch attempts, logs and review digest.

## From a GitHub issue to human review

In the local desk, paste an issue link such as `https://github.com/owner/project/issues/123`. You may also paste the repository URL and supply the issue text. The API fetches the issue title and body, records its update time, and pins the current default branch to a commit SHA. It does not assume the bug still exists on that revision. A public issue does not authorize publication.

If you know the location, include `package/module.py:42` or `package/module.py:42-45` in the description. Otherwise the planner can use a production traceback frame. For a unique region the local model receives the failing test excerpt and source. It gets one retry on malformed or unchanged output. Evidence-based edits can supplement the model proposal. If this path fails the workflow can try the general multi-file agent. All changes still require a passing Docker verification and an explicit human decision. The report includes the source SHA and issue URL when available.

## Follow a run

The service streams LangGraph node completions into a job record. The browser polls that record for progress and offers a downloadable report. The planner scores symbols, local dependencies and prior review paths. For semantic reranking, install nomic-embed-text with Ollama and set REPOPILOT_EMBED=1 before starting the server. A failed embedding call falls back to lexical ranking.

For an issue like `add(2,3) == 5`, the generator can turn an explicit example into a new temporary test if the original suite passes. Only a reproduced failure triggers repair. Check the [data flow and trust boundaries](ARCHITECTURE.md).

The public site runs the three packaged examples with Pyodide in the browser. Only the local service can download repositories, run Ollama and Docker, or request a draft PR.

## Approval and GitHub writes

Publishing is disabled by default. To enable it, provision REPOPILOT_REVIEW_KEY as a strong private review secret and REPOPILOT_GITHUB_TOKEN as a fine-grained token scoped to a repository you control with contents and pull request write permissions. Supply them through your local environment. Never commit them.

Inspect the complete diff and logs before approving. The review key and exact report digest are required. RepoPilot checks the base SHA again, creates a new codex/repopilot-* branch and opens a draft PR. It never merges. A failed publication may leave a branch. Check GitHub before retrying. Approval is limited to 30 current in-memory reports. SQLite retains 100 local reports for inspection, including diffs and logs. Keep the reports directory private.

## Tests and MCP

~~~sh
python -m pytest -q
python smoke.py
python -m pilot.tools
~~~

The first command runs offline tests. Set PILOT_DOCKER_TEST=1 after building the image to exercise real pytest containers with a deterministic two-file proposal. GitHub Actions runs that integration test. The separate smoke script asks the live model for an arithmetic fix and prints the diff without executing it. Neither test measures general repair accuracy.

The last command starts an MCP stdio server. Configure your client to use the virtual environment Python executable, arguments -m pilot.tools and this directory as its working directory. The tools map_issue and investigate produce evidence. Neither exposes publishing.

## Limits

The local service targets small, trusted, public Python repositories using the standard library and pytest. No dependency installation, non-Python fixtures, private clones or cross-repository forks. A passing suite stops the run unless the issue contains a literal example that can reproduce the failure. Missing dependencies can prevent reproduction. The model sees limited context and can misdiagnose an issue.

Treat model output and repository code as untrusted. Docker reduces exposure but is not a hostile-code security boundary. Use a disposable machine for unfamiliar code. Repository tests can falsify logs, hide failures or miss the reported problem. Check the evidence yourself and review any CI workflows that a branch push might trigger. Do not put sensitive data in issues or reports.

## License

[MIT License](LICENSE) © 2026 Charan Neelam.
