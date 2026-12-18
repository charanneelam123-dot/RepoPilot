"""Paired evaluation. Freeze candidate selection before scoring against references."""

import json
from pathlib import Path
import sys
from .enhance import prepare
from .run import cases, MODELS
from .score import replay, summarize
from pilot.localized import fingerprint, prompt_for
from pilot.evidence import choose

LOGS = (Path("bench/qwen-v2.jsonl"), Path("bench/llama-v2.jsonl"))


def predictions(root, logs=LOGS, models=MODELS):
    tasks = dict(prepare(root))
    expected = {k for k in tasks}
    if len(expected) != 105:
        raise ValueError("Expected 105 unique bugs")
    candidates = []
    for model, path in zip(models, logs, strict=True):
        rows = list(map(json.loads, path.read_text(encoding="utf8").splitlines()))
        if len(rows) != 105 or {r["case"] for r in rows} != expected:
            raise ValueError("Incomplete or duplicate cases")
        for row in rows:
            key = row["case"]
            task = tasks[key]
            attempts = row["attempts"]
            if row["model"] != model or row["test_hash"] != fingerprint(task["test"]):
                raise ValueError("Model or regression evidence changed: " + key)
            if attempts[0]["prompt_hash"] != fingerprint(prompt_for(**task)):
                raise ValueError("Initial prompt changed: " + key)
            if (
                not 1 <= len(attempts) <= 2
                or row["prediction"] != attempts[-1]["prediction"]
            ):
                raise ValueError("Invalid attempt trace")
            if len(attempts) > 1 and not attempts[0]["error"]:
                raise ValueError("Unexpected retry")
            pred, reason = choose(task, attempts)
            candidates.append(
                dict(
                    case=key,
                    model=model,
                    seconds=row["seconds"],
                    prediction=pred,
                    raw=row["prediction"],
                    method=reason,
                    calls=len(attempts),
                )
            )
    return candidates


def compare(root, selected, models=MODELS):
    refs = {x["case"]: x["new"].strip() for x in list(cases(root))[:105]}

    def score(rows):
        return replay(
            root,
            [
                row | dict(exact=row["prediction"].strip() == refs[row["case"]])
                for row in rows
            ],
        )

    # Model-only and hybrid differ on a small subset. Avoid replaying identical edits twice.
    original = score([r | dict(prediction=r["raw"]) for r in selected])
    changed = iter(score([r for r in selected if r["prediction"] != r["raw"]]))
    compiled = []
    for row, raw in zip(selected, original, strict=True):
        result = next(changed) if row["prediction"] != row["raw"] else raw
        if "unscored" in [result["outcome"], raw["outcome"]]:
            raise ValueError(row["case"])
        compiled.append(
            result
            | dict(
                method=row["method"],
                calls=row["calls"],
                raw=raw["prediction"],
                raw_outcome=raw["outcome"],
            )
        )
    return dict(
        summary=summarize(compiled, models),
        model_only=summarize(original, models),
        rows=compiled,
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if len(sys.argv) not in (2, 4):
        raise SystemExit("Expected dataset path and optionally two logs")
    logs = tuple(map(Path, sys.argv[2:])) or LOGS
    report = compare(root, predictions(root, logs))
    print(report["model_only"], report["summary"])
    output = Path(
        "docs/assets/comparison.json" if logs == LOGS else "reports/new-comparison.json"
    )
    output.write_text(json.dumps(report, indent=2), encoding="utf8")
