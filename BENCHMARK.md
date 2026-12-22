# How often does a small model recover a maintainer's fix?

## Final evaluation · 105 additional bugs across 12 projects

**101/105 (96.2%) passed strict verification.** Across those 101 cases, the same 215 test IDs ran on the failing originals, passing maintainer controls and passing AI patches. Two additional repairs restored imports. They receive no strict credit because the original tests could not be collected.

[Final Docker run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/51064166750) · [Case evidence](docs/assets/fresh.json) · [Fixed manifest](bench/fresh.json)

| Outcome | Cases |
| --- | --- |
| Already passed before repair | sanic/2, scrapy/7 |
| Import recovered | youtube-dl/39, youtube-dl/42 |

The [earlier run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50784680639) scored 98/105. Isolating legacy pytest plugins and running explicit unittest helpers alongside named tests let us reproduce two previously blocked bugs. RepoPilot then generated patches for both. Some baseline results vary between runs. The score above uses a single replay and keeps all 105 cases in the denominator.

The initial three-round evaluation scored [80/105](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50773969238). The final result includes subsequent environment work and model retries. GPT-6.3 Astra selected files and generated edits using repository search, public tests and failure logs. No per-bug repair rules supplied patches. People updated the harness and restarted interrupted runs. The cases were new to this evaluation, with unknown training exposure. These results cover the named tests only.

## Follow-up on 105 additional bugs

[Docker run 50714255008](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50714255008) · [Case evidence](docs/assets/followup.json) · [Frozen manifest](bench/holdout.json)

**100/105 (95.24%)** failed before repair and passed afterward with identical test IDs. Tornado/3 and Scrapy/24 reproduced in historical environments and passed with [model-generated patches](bench/held-9.jsonl). The [previous replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50714203863) also verified 100 cases.

Five cases remain outside the strict score. YouTube-dl/38, YouTube-dl/40 and Scrapy/33 failed during import before tests could run. Their patched versions passed the same tests as the maintainer controls. Black/21 and Scrapy/11 already passed on the original code under both Python 3.8.20 and 3.8.3.

The first frozen evaluation produced 80/105. Later rounds used corrected dependencies and fixtures, more model retries and coordinated multi-file edits. Humans adjusted the harness and restarted runs. The model selected files and generated patches without rule-based fixes. This is development on a previously held-out set, not an untouched first-pass score. Training exposure is unknown.


## New 105-case holdout

The [frozen run](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50574850073) verified 80 of 105 cases (76.2%) across eleven projects. Of 85 reproducible cases, 78 passed on the first round and two more on retry. Five remained unresolved. Nineteen failed the baseline requirement and one failed the maintainer control. All remain in the denominator. [Case report](docs/assets/holdout.json) and [fixed manifest](bench/holdout.json).

The cases were selected before inference by deterministic ordering from projects supported by the core container, excluding the previous 105 IDs. Model training exposure is unknown. A local controller used model-only search, GitHub Docker results and up to three rounds. Quota interruptions required restarting the controller. Later environment changes are separate follow-ups.

## Repository discovery

[First replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50494081322) and [final replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50570549988) on 105 selected BugsInPy cases across 17 projects. [Case evidence](docs/assets/repository.json) includes selected paths and test IDs.

| Measure | First proposals | After retries |
| --- | ---: | ---: |
| Named regressions passed | 103 | 105 |
| Same file as maintainer | 102 | 103 |

The [agent](bench/repo_model.py) sees a filtered Python source index, matching symbols, a regression excerpt and a saved baseline failure. Tracebacks may identify files. It requests reads or literal searches and submits exact edits to one file. The benchmark harness knows the maintainer path for setup and scoring. The generator does not receive that label, previous file-level answers or reference patches. No repair rules supplied candidates.

Generation and GitHub verification ran separately. Docker replayed [initial edits](bench/repo-round1.jsonl) and [revisions](bench/repo-round2.jsonl) against the same named tests with failing originals and passing maintainer controls. The two retries used additional regression context and failed attempts. After a stalled pandas retry, the agent was updated to retain multiple files in context. This was an iterative development evaluation, not a blind one-shot run. Scrapy/20 and tornado/2 passed with different files. Regression success alone cannot establish equivalence across other inputs.

To replay frozen proposals, dispatch **Repository discovery trials** at commit `25d33e1`. The earlier file-level and localized studies below use different inputs. The separate live CLI uses a local checkout and Docker and was tested with a simulated retry. The interactive website displays saved benchmark evidence.

## File-level model-only trial

| Docker replay | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: |
| [Initial proposals](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50488709561) | 103 | 2 | 0 |
| [All 105 after feedback](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50489489508) | 105 | 0 | 0 |

[Inspect test IDs and edits](docs/assets/trials.json) or review the frozen [first proposals](bench/file-round1.jsonl) and [two revisions](bench/file-round2.jsonl). The final run used commit `ea86a10`. Each case required the same named tests to fail on the buggy module and pass on both the maintainer version and a generated edit. The maintainer version serves only as a positive control.

[Generation](bench/file_model.py) used GPT-6.3 Astra through the authenticated Codex CLI. Each prompt included one unmarked buggy module, a regression excerpt and the original failure log tail. The model selected its own edit locations. The generator can request corrections for invalid syntax, JSON or ambiguous anchors before testing. First-attempt counts refer to the first patch tested in Docker.

For `tqdm/7` and `thefuck/4`, another model call received the previous failed edit, its failure output and the full test module. Both revisions passed. No manual patch edits, mutation search or rule-based fixes contributed to these 105 results. GitHub Actions replays frozen proposals. Model generation and the handoff between runs were separate steps.

These public cases were used during development and may appear in model training data. This trial does not measure performance on unseen bugs, repository-wide file selection or complete test suites. It uses the reconstructed environments described below. The earlier localized Qwen experiment used different prompts, models and search budgets.

To reproduce verification, dispatch [File-level model trials](.github/workflows/file-model.yml). Extract the eight artifacts from one run as `reports/history-GROUP-RUNID.jsonl`. With shell glob expansion, run `python -m bench.report_trials --file-only reports/history-*-RUNID.jsonl` using the numeric run ID. The model-only report rejects other candidate sources.

## Historical syntax-tree experiments

On the same 105 historical bugs, Qwen 3B went from 2 to 6 reference matches with regression examples and a retry. Adding evidence-based rules brought the total to 9. The 3B configuration still missed 96 reference edits. Llama reproduced no fixes on its own in either round.

## Qwen2.5-Coder 14B

The larger model reached 19/105 on its own (18.10%) and 20/105 with the existing rules (19.05%). Among the rule-assisted proposals, 78 produced different syntax trees, five were rejected and two were unchanged. A different tree might still work. This comparison cannot establish the number of resolved issues.

[Docker evidence](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50451174790) covers 14 isolated regression examples. The model passed 1/7 original probes and 6/7 additional examples. With rules it passed 5/7 and 6/7 respectively. Four of those five original passes survived extra edge cases. The additional examples were chosen after earlier experiments. These figures cannot be extrapolated to all 105 cases.

I resumed after 95 cases with the same model digest. Generation used 134 calls over 105 distinct cases, with a median of 64.739 seconds and p95 of 293.231 seconds. The generation process took pre-exported inputs containing the buggy file, location, faulty lines and test excerpt. It verified prompt hashes on resume. The scoring step checked the initial prompts and test hashes against both earlier Qwen runs. The interactive proposals were excluded.

Replaying 7B then 3B after invalid or unchanged edits used 160 calls for the same 20 matches. Switching overhead is excluded. The smaller models did not improve the score.

[Recorded attempts](bench/qwen14.jsonl) · [Full replay results](docs/assets/strong.json)

After preparing the archive and context, run `python -m bench.strong reports/data` to rescore. For new predictions use `python -m bench.enhance reports/data reports/new14.jsonl qwen2.5-coder:14b` with the model installed.

## Scorer validation

Run `python -m pytest -q bench/reference_checks.py` after preparing the archive and dataset in reports/data. Each of the 105 cases supplies the maintainer patch as a positive control and the unchanged buggy lines as a negative control. This tests patch placement and full-file syntax comparison only. It gives the scorer the answer and earns no agent credit. The project regression suites are separate.

An earlier scorer rejected two known fixes. It read indentation from a blank line in httpie/4 and forced an exception handler into the wrong block in pandas/135. The corrected scorer uses the first nonblank line and retries the supplied indentation only on a syntax error. All saved predictions were rescored without regenerating edits.

## Separate interactive review

Codex proposed one replacement per case from localized source and test excerpts during an interactive review. I froze [the 105 edits](bench/interactive.json) before scoring this batch. The session had prior exposure to earlier experiments on these cases, including some successful edits. This is a development-set comparison, outside the autonomous RepoPilot leaderboard. Generation was interactive and only scoring is reproducible.

[Full-file replay](docs/assets/interactive.json) produced **47/105** matching syntax trees (44.76%), 58 different trees and no rejected edits. Different trees require behavioral tests. None of these counts measures how many original project suites passed. The seven original probes and seven post-hoc examples in CI are isolated fixtures.

After preparing the archive, run `python -m bench.interactive reports/data`. The scorer checks the normalized proposal SHA-256 and rejects missing or duplicate cases.

## Does a bigger model help?

| Configuration | Model only | With rules | Recorded calls | Median | p95 |
|---|---:|---:|---:|---:|---:|
| Qwen 3B | 6/105 | 9/105 | 157 | 6.110 s | 13.552 s |
| Qwen 7B | 7/105 | 9/105 | 156 | 15.194 s | 46.295 s |
| 7B with 3B fallback (replay) | 8/105 | 10/105 | 201 | 16.429 s | 52.862 s |

I verified identical first-prompt and test hashes for all 105 pairs. The models shared five rule-assisted matches. Each found four the other missed. The fallback checks the last validation error after two 7B attempts and tries the saved 3B result on those 28 cases. It recovered black/3. It cannot detect a plausible but incorrect edit. One extra match on this development set is weak evidence of general improvement.

Times sum recorded generation attempts per case, excluding an interrupted request and downtime. Replay omits model switching overhead. The benchmark provides faulty lines and a test excerpt, and measures full-file syntax-tree agreement. It cannot establish end-to-end resolution.

[7B predictions and model digest](bench/qwen7.jsonl) · [Scored cases including fallback](docs/assets/scale.json)

After preparing the dataset and context below, run `python -m bench.scale reports/data` to replay. For new predictions use `python -m bench.enhance reports/data reports/new7.jsonl qwen2.5-coder:7b` with Ollama running and the model installed.

## Paired rerun

| Configuration | Original | Test-guided model | Model + rules | Median time, original → rerun | p95, rerun |
|---|---:|---:|---:|---:|---:|
| Qwen2.5-Coder 3B | 2/105 | 6/105 | 9/105 (8.57%) | 2.747 → 6.110 s | 13.552 s |
| Llama 3.2 | 0/105 | 0/105 | 4/105 (3.81%) | 3.744 → 6.976 s | 22.910 s |

Each number is a **full-file syntax-tree match** on one final proposal per case. The raw and hybrid columns reuse the same inference records. The exercise supplies the faulty location, so these figures cannot measure discovery or end-to-end issue resolution. Unchanged, malformed and empty proposals remain in the denominator.

[Compare all results](https://charanneelam123-dot.github.io/RepoPilot/#results) · [Qwen traces](bench/qwen-v2.jsonl) · [Llama traces](bench/llama-v2.jsonl) · [Scoring code](bench/comparison.py)

### What changed

- Model digests, original files, case IDs and scoring stayed fixed. No weights were trained. The second round used source context and test excerpts from the historical regression test files at the fixing revisions. The corrected implementation was excluded from the prompts. Tests may directly reveal expected values, and some excerpts are truncated.
- The new prompt uses plain code with a 136-token response limit. A malformed, empty or unchanged response gets one retry. Qwen used 157 recorded model calls and Llama used 153. Request times include retries, exclude scoring and Docker, and retain two Llama outliers over 200 seconds. An interrupted request was restarted at the last saved case and has no recorded timing.
- [Rules](pilot/evidence.py) use test evidence such as command arguments or exception names. They activated on the same seven bugs for both models. The rules were developed after inspecting examples in this dataset. Treat the results as development scores. They do not estimate performance on unseen repositories.
- Qwen lost its two original exact matches in the test-guided model-only run. The rules recovered those cases and added a platform delimiter fix. All four Llama matches came from rules. More context and retries increased median latency for both models.

### What actually passed in Docker

The [paired replay](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50295430369) checked the same seven isolated functions or blocks as the first experiment. Each original failed, and each upstream repair passed. We ran additional edge cases on every passing second-round candidate.

| Configuration | Original seven probes | Seven probes plus edge cases |
|---|---:|---:|
| Qwen, original prompt | 2/7 | Not measured |
| Llama, original prompt | 0/7 | Not measured |
| Qwen, test-guided | 1/7 | 0/7 |
| Llama, test-guided | 0/7 | 0/7 |
| Qwen with rules | 5/7 | 4/7 |
| Llama with rules | 5/7 | 4/7 |

The model-only Qwen score improved across the 105 syntax comparisons but dropped on these seven behavioral probes. In pandas 76 the model caught overflow but dropped the existing TypeError handler. The rule preserved the old exceptions. For youtube-dl 11 the rule handled integer input but failed when given a float. Both are examples of a plausible patch passing a narrow test while leaving a real failure.

The hybrid rows share the same rule edits on five passing probes. They are correlated. The remaining two cases, youtube-dl 28 and tqdm 7, failed the original checks.

**Follow-up verification.** Seven additional cases were chosen after seeing Qwen's new matches. The [spot checks](bench/spotcheck.py) tested platform-specific path splitting, argument replacement, HTTP header case, file output, Unicode decoding, exception handling and a CLI option. All seven original cases failed. All seven upstream controls and all seven Qwen hybrid candidates passed. Together with the two existing checks, this gives targeted behavioral evidence for all nine of Qwen's matched edits. These fixtures use extracted code and lightweight stand-ins. None of these ratios measures the success rate of running 105 complete repositories. [Engineering test results](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50295430071) are tracked separately.

### Reproduce the comparison

Run the one-command replay below for the saved experiment. To perform fresh inference after preparing the data, use new log files so the original traces stay intact.

~~~sh
python -m bench.enhance reports/data reports/qwen-new.jsonl qwen2.5-coder:3b
python -m bench.enhance reports/data reports/llama-new.jsonl llama3.2
python -m bench.comparison reports/data reports/qwen-new.jsonl reports/llama-new.jsonl
~~~

The comparison checks 105 unique cases per model and verifies the test excerpt and first prompt hashes before scoring. The [Docker replay](bench/controls.py) repeats the same seven behavioral probes separately from the full-file comparison. The [additional checks](bench/spotcheck.py) target new matches selected after scoring. These are diagnostic examples, not a second independent benchmark.

## Original experiment

In the first run Qwen reproduced two changes in 105 attempts. Llama reproduced none.

[Explore the data](https://charanneelam123-dot.github.io/RepoPilot/#results) · [Raw predictions](bench/results.jsonl) · [File hashes](bench/manifest.json) · [Scorer](bench/score.py)

## Recorded run

| Measure | Qwen2.5-Coder 3B | Llama 3.2 |
|---|---:|---:|
| Distinct historical bugs | 105 | 105 |
| Trimmed replacement exactly matches | 2 | 0 |
| Full module matches reference syntax tree | 2 (1.90%) | 0 |
| Different syntax tree | 63 | 50 |
| Rejected by edit or syntax checks | 22 | 38 |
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
## Running the named upstream tests

[Run 50472250568](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50472250568) used commit `19ed60a`. The [case report](docs/assets/localized.json) includes the first passing replacement.

| First passing proposal | Cases |
| --- | ---: |
| Saved model proposal | 48 |
| Model revision | 15 |
| Rule-assisted selection | 1 |
| Static mutation or search | 38 |
| Unresolved | 3 |
| Blocked | 0 |

In the [previous trial](https://github.com/charanneelam123-dot/RepoPilot/actions/runs/50465005109) model proposals passed 58 cases. We retried the other 47 with Qwen 7B using failed model attempts and logs. Of 26 nonempty proposals, five added model passes. Four replaced rule-assisted passes and one resolved Sanic.

The model subtotal was 63/105. With rules the total reached 102/105. The unresolved cases were `tqdm/6`, `tqdm/7` and `pandas/135`. One reason to review even green cases is `pandas/50`. It assigns `np.nan` to a comparison mask, which can become true in a Boolean array. The named tests do not establish correctness across comparison operators.

The [Docker trial](.github/workflows/history.yml) replays saved proposals for the same 105 localized BugsInPy cases. The runner checks that the original code fails and the maintainer version passes with the same test IDs. The maintainer patch is a control only. An edit earns a pass only when those same tests pass. Setup failures count against the denominator.

The runner tries saved Qwen2.5-Coder edits in descending size (14B, 7B, 3B), then available model revisions from earlier failure logs, then rule-assisted predictions and static edits. It stops at the first pass. Multiple attempts make this a test-selected result. The model subtotal combines checkpoints and retries. It is unsuitable as a single-model accuracy estimate.

We inspected failures and refined repair rules on this set. We also screened for suspicious edits after finding a leaked prompt marker and hard-coded plot ticks. These screens can reject valid solutions and miss other overfitting. Neither group has been evaluated on an unseen split. The runner receives the affected lines and test excerpts. It does not attempt issue localization or execute full project suites.

Environment reconstruction varies by case. Most projects use an archived buggy checkout with regression tests restored. Some use compatible binary packages with the affected module substituted. Native builds use a fixed checkout with the buggy module restored before compilation. See [checkout and execution](bench/history.py) for the exact choices.

To reproduce, dispatch **Original regression trials** on the recorded commit. Download all eight history artifacts from one run, name each extracted file `history-GROUP-RUNID.jsonl`, then run `python -m bench.report_trials reports/history-*-RUNID.jsonl` with the numeric ID substituted and shell glob expansion enabled. The report rejects incomplete or mixed runs. This replays frozen edits without making live model calls.
