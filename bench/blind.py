"""Local inference from pre-exported tasks. No reference files or scorers imported."""

from pathlib import Path
import json
import sys
import httpx
from pilot.localized import solve, fingerprint, prompt_for


def generate(tasks, out, model):
    if len(tasks) != 105 or len(dict(tasks)) != 105:
        raise ValueError("Require 105 distinct tasks")
    if any(
        set(task) != {"path", "source", "start", "old", "test"} for _, task in tasks
    ):
        raise ValueError("Unexpected input fields")
    previous = (
        list(map(json.loads, out.read_text(encoding="utf8").splitlines()))
        if out.exists()
        else []
    )
    done = {r["case"] for r in previous}
    if len(done) != len(previous) or done - set(dict(tasks)):
        raise ValueError("Duplicate or foreign case in checkpoint")
    with httpx.Client(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=600
    ) as client:
        tag = next(
            t
            for t in client.get("/api/tags").json()["models"]
            if t["name"].removesuffix(":latest") == model
        )
        for row in previous:
            if row["model"] != model or row["model_digest"] != tag["digest"]:
                raise ValueError("Checkpoint is from a different model")
            if row["test_hash"] != fingerprint(dict(tasks)[row["case"]]["test"]):
                raise ValueError("Checkpoint test changed")
            if row["attempts"][0]["prompt_hash"] != fingerprint(
                prompt_for(**dict(tasks)[row["case"]])
            ):
                raise ValueError("Checkpoint prompt changed")
        for i, (key, task) in enumerate(tasks):
            if key in done:
                continue
            attempts = solve(client, model, **task)
            row = dict(
                case=key,
                model=model,
                model_digest=tag["digest"],
                test_hash=fingerprint(task["test"]),
                attempts=attempts,
                prediction=attempts[-1]["prediction"],
                seconds=round(sum(a["seconds"] for a in attempts), 3),
            )
            with out.open("a", encoding="utf8") as handle:
                print(json.dumps(row), file=handle)
            if i % 10 == 0:
                print(i + 1, key, len(attempts), row["seconds"], flush=True)


if __name__ == "__main__":
    generate(
        json.loads(Path(sys.argv[1]).read_text(encoding="utf8")),
        Path(sys.argv[2]),
        sys.argv[3],
    )
