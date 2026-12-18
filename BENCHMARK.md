# How often does a small model recover a maintainer's fix?

Qwen reproduced two changes in 105 attempts. Llama reproduced none. Even with the faulty region marked, both models often returned a different, syntactically valid program. This is why RepoPilot makes a failing example and verification a prerequisite for human review.

[Explore the data](https://charanneelam123-dot.github.io/RepoPilot/#results) · [Raw predictions](bench/results.jsonl) · [File hashes](bench/manifest.json) · [Scorer](bench/score.py)

## Recorded run

| Measure | Qwen2.5-Coder 3B | Llama 3.2 |
|---|---:|---:|
| Distinct historical bugs | 105 | 105 |
| Trimmed replacement exactly matches | 2 | 0 |
| Full module matches reference syntax tree | 2 (1.90%) | 0 |
| Different syntax tree | 61 | 50 |
| Rejected by edit or syntax checks | 24 | 38 |
| Unchanged | 13 | 9 |
| Empty or unusable response | 5 | 8 |
| Median response | 2.747 s | 3.744 s |
| p95 response | 6.998 s | 7.878 s |
| Sum of request times | 358.47 s | 451.19 s |
| External inference API fees | $0 | $0 |

Local Ollama request times include model startup when needed and parsing. Model runs were sequential on one Windows machine with other work in progress. Hardware, electricity and CI costs were not metered. This is too small a difference in matches to claim model superiority.

## Two changes worth inspecting

- [Luigi 24](https://github.com/soarsmu/BugsInPy/tree/11c5f1eea954a42132cfd06bf257766a7963e0fd/projects/luigi/bugs/24). Spark configuration values already travel as separate command arguments. Quoting them again changes the literal value. Qwen removed the embedded quotes.
- [pandas 76](https://github.com/soarsmu/BugsInPy/tree/11c5f1eea954a42132cfd06bf257766a7963e0fd/projects/pandas/bugs/76). An integer conversion can overflow. Qwen added OverflowError to the existing exception tuple.

## What was measured

The [selection script](bench/run.py) orders BugsInPy patches by a SHA-256 hash of their dataset path, retains one contiguous replacement in a single Python hunk, and takes the first 105 cases across 17 projects. This excludes harder multi-hunk and insertion-only changes. The model received a filename, local context and the marked original lines. It had one attempt, temperature zero, seed 42 and 96 output tokens. Neither the expected replacement nor the fixed source entered the model prompt. Public code may have appeared in training.

This measures **localized reconstruction** through RepoPilot's edit validator. The model was given the location. It did not search all 105 complete repositories or execute their original test suites. A different AST can be correct and a matching AST alone cannot establish runtime correctness. The scorer first checks that substituting the known patch reproduces the reference syntax tree. Eight pandas source files were reconstructed by reversing the recorded edit and validating the resulting Git blob prefix. The remaining 97 came directly from historical source URLs.

## Behavioral checks

[Docker replay](.github/workflows/evidence.yml) checks seven isolated regressions with small hand-authored examples. Each must fail on the original and pass on the upstream control before model output is evaluated. The subset includes the two matching edits and was selected for ease of isolation after seeing results. Functions are extracted without decorators. The pandas probe isolates the conversion block with a fake object that raises OverflowError. These are targeted controls, not an independent accuracy sample.

The [GitHub Actions replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50219723964) reproduced all seven failures and all seven upstream fixes.

| Isolated probe | Qwen | Llama |
|---|---|---|
| Luigi 24, Spark argument quoting | Passed | Invalid |
| pandas 76, integer overflow | Passed | Invalid |
| thefuck 21, missing subcommand | Failed | Failed |
| thefuck 32, command boundary | Failed | Failed |
| youtube-dl 11, numeric input | Invalid | Failed |
| youtube-dl 28, Unicode range | Failed | Failed |
| tqdm 7, hyphenated words | Invalid | Empty |

Invalid means the candidate could not be parsed or the targeted block could no longer be extracted. Empty means no usable replacement was returned. Every executable candidate ran in a fresh Docker container. The engineering suite ran separately and [passed 157 tests](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50219723877).

## Reproduction

After installing the dependencies and building the Docker image in the [setup guide](README.md), run the following from the repository root.

~~~sh
python -m bench.reproduce
~~~

To generate another set of predictions, serve Ollama locally with qwen2.5-coder:3b and llama3.2 installed, then run the following. The new file resumes if interrupted. Model digests and token counts are recorded for comparison.

~~~sh
python -m bench.run reports/data --out reports/new.jsonl
~~~

See [architecture](ARCHITECTURE.md) for the separate repository-level workflow.
