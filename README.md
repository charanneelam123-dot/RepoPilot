# RepoPilot

[![Repair checks](https://github.com/charanneelam123-dot/RepoPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/charanneelam123-dot/RepoPilot/actions/workflows/ci.yml)

Give RepoPilot a public GitHub URL and a reproducible Python bug. It runs the original tests first. If they fail, a local language model proposes edits. You can inspect the diff, compare test output and decide whether to open a draft pull request.

## Run locally

Use Python 3.12, Docker with Linux containers and Ollama. From the repository root, activate a fresh virtual environment, then run

~~~sh
python -m pip install -r requirements.txt
docker build -t repopilot-tests:1 .
ollama pull qwen2.5-coder:3b
python -m uvicorn pilot.api:app --host 127.0.0.1 --port 8000
~~~

Open [the repair desk](http://127.0.0.1:8000) or [API docs](http://127.0.0.1:8000/docs). Keep Ollama running on loopback port 11434. Override the installed model with REPOPILOT_MODEL. The API expects X-Pilot set to local on POST /runs. Keep this single-user app on loopback.

## What happens on a run

1. Fetch a snapshot of the default branch pinned to its commit SHA. Only Python files enter the test container. The loader limits compressed size to 8 MB, expanded size to 20 MB and individual Python files to 150 KB.
2. Run pytest in a fresh non-root container with networking disabled, a read-only root filesystem, temporary scratch storage, no host mounts, one CPU, 512 MB memory and a 60-second timeout.
3. Rank paths and imported modules using the issue and failure log. Pass excerpts from up to eight files to Ollama. LangGraph allows two attempts against the original snapshot.
4. Reject ambiguous replacements, syntax errors and edits to recognized test paths. Re-run pytest on the changed snapshot. Only an originally failing run followed by the same reported test IDs all passing reaches review.
5. Download the JSON report. It contains the issue, commit, dependency map, diagnosis when available, patch attempts, logs and review digest.

## Approval and GitHub writes

Publishing is disabled by default. To enable it, provision REPOPILOT_REVIEW_KEY as a strong private review secret and REPOPILOT_GITHUB_TOKEN as a fine-grained token scoped to a repository you control with contents and pull request write permissions. Supply them through your local environment. Never commit them.

Inspect the complete diff and logs before approving. The review key and exact report digest are required. RepoPilot checks the base SHA again, creates a new codex/repopilot-* branch and opens a draft PR. It never merges. A failed publication may leave a branch. Check GitHub before retrying. Only the last 30 reports remain available in memory and restarting clears them.

## Tests and MCP

~~~sh
python -m pytest -q
python smoke.py
python -m pilot.tools
~~~

The first command runs offline tests. Set PILOT_DOCKER_TEST=1 after building the image to exercise real pytest containers with a deterministic two-file proposal. GitHub Actions runs that integration test. The separate smoke script asks the live model for an arithmetic fix and prints the diff without executing it. Neither test measures general repair accuracy.

The last command starts an MCP stdio server. Configure your client to use the virtual environment Python executable, arguments -m pilot.tools and this directory as its working directory. The tools map_issue and investigate produce evidence. Neither exposes publishing.

## Limits

This first version targets small, trusted, public Python repositories using the standard library and pytest. No dependency installation, non-Python fixtures, private clones or cross-repository forks. A passing original suite stops the run. Missing dependencies can prevent reproduction. The model sees limited context and can misdiagnose an issue.

Treat model output and repository code as untrusted. Docker reduces exposure but is not a hostile-code security boundary. Use a disposable machine for unfamiliar code. Repository tests can falsify logs, hide failures or miss the reported problem. Check the evidence yourself and review any CI workflows that a branch push might trigger. Do not put sensitive data in issues or reports.
