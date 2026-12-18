# Inside a repair run

A public demo is served from GitHub Pages. The full service listens on localhost. They use the same interface, with different execution environments.

~~~mermaid
flowchart LR
  A[FastAPI or MCP] --> Intake[Issue URL or developer description]
  Intake --> B[Pin GitHub commit]
  B --> C[Docker baseline]
  C --> D{Failing case?}
  D -- no --> E[Generate literal issue example]
  E --> F{Reproduced?}
  F -- no --> G[Stop with report]
  F -- yes --> H[Planner]
  D -- yes --> H
  H --> Focal{Unique location?}
  Focal -- yes --> LLM[Local edit with failing test]
  LLM --> Rules[Test evidence and syntax checks]
  Rules --> J
  Focal -- no --> I[Ollama debugging agent]
  I --> J[Validate unique edits]
  J --> K[Fresh Docker verifier]
  K -- failed, one retry left --> I
  K -- exhausted --> G
  K -- same tests passing --> L[Review diff and digest]
  L -- explicit approval via API --> M[Recheck base SHA and draft PR]
~~~

## Who gets to do what?

| Component | Can read | Can change |
|---|---|---|
| Repository loader | Public Python source at one SHA | In-memory snapshot |
| Planner | Import graph, test failures, recent paths | Ordered context and plan |
| Debugger | Source excerpts and issue | Proposed substitutions |
| Verifier | Old and proposed snapshots | Temporary container filesystem |
| Reviewer | Diff, event timeline and logs | One pending approval |
| GitHub publisher | Reviewed patch, SHA and scoped token | One branch and draft PR |

The planner is a deterministic LangGraph node. It parses Python symbols without importing them, follows relative imports, and can rerank up to 24 candidate files with local Nomic embeddings. Its final context contains at most eight excerpts. If embedding fails, the report records the fallback. Only the debugging node needs a generative model. Verification uses process results and pytest evidence.

## Evidence and memory

The service retains 100 local reports in SQLite. Up to five recent review-ready or published runs on the same repository supply a small ranking bonus for previously changed paths. Past approvals never carry forward. Only in-process reports can be approved. A restart leaves history available for inspection and removes pending approvals.

The sample issue `add(2,3) == 5` can generate a test when the suite is green. The generator accepts literal arguments and an expected literal for a unique function. Its test stays in the report and the temporary container. It is not included in the PR. The model cannot edit the generated test.

## Operational boundaries

Run on a disposable host, bind only to loopback and use one server process. The review secret and GitHub token stay with the server. An untrusted repository may print false pytest output, invoke arbitrary Python inside Docker or affect CI when a branch is pushed. Inspect every changed line. Network isolation, non-root execution, no mounts, read-only root, dropped capabilities, a bounded temporary filesystem and limits on CPU, RAM, time and processes reduce risk. They do not make this suitable for a public multi-tenant execution service.

A proposed change with a missing, skipped or extra test, a nonzero exit, or truncated output cannot reach review. Unfamiliar layouts, imported dependencies and legacy environments may block a run. The public site never accepts arbitrary code or GitHub credentials.
