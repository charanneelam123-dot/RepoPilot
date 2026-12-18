"""Pass only pre-fix modules and regression examples to inference. Score separately."""

from pathlib import Path
import sys
import json
import hashlib
import httpx
from pilot.localized import solve, fingerprint
from .run import cases
from .archive import CACHE


def prepare(root):
    contexts = json.loads(Path("reports/context.json").read_text())
    hashes = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
    tasks = []
    for x in list(cases(root))[:105]:
        key = x["case"]
        raw = (CACHE / (key.replace("/", "-") + "-base.txt")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == hashes[key]["base"]
        source = raw.decode().replace("\r\n", "\n")
        start = sum(map(len, source.splitlines(keepends=True)[: x["line"] - 1]))
        old = x["old"]
        assert source[start : start + len(old)] == old, key
        test = contexts[key]["test"]
        assert test.strip(), key
        tasks.append(
            (key, dict(source=source, path=x["file"], start=start, old=old, test=test))
        )
    return tasks


def run(root, out, model):
    tasks = prepare(root)
    done = (
        {r["case"] for r in map(json.loads, out.read_text().splitlines())}
        if out.exists()
        else set()
    )
    with httpx.Client(
        base_url="http://127.0.0.1:11434", trust_env=False, timeout=240
    ) as client:
        tag = next(
            t
            for t in client.get("/api/tags").json()["models"]
            if t["name"].removesuffix(":latest") == model
        )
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
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
