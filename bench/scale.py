"""Compare Qwen sizes without changing any prompt or using correctness to select patches."""

from pathlib import Path
import json
import sys
from .comparison import compare, predictions

SMALL = "qwen2.5-coder:3b"
LARGE = "qwen2.5-coder:7b"
TRACE = Path("bench/qwen7.jsonl")
BASE = Path("bench/qwen-v2.jsonl")


def read_log(path, expected_model):
    rows = list(map(json.loads, path.read_text(encoding="utf8").splitlines()))
    index = {r["case"]: r for r in rows}
    if len(index) != 105 or len(rows) != 105:
        raise ValueError("Expected exactly one record for each of 105 bugs")
    if {r["model"] for r in rows} != {expected_model} or len(
        {r["model_digest"] for r in rows}
    ) != 1:
        raise ValueError("Model changed during run")
    return index


def verify_pair(small, large):
    if small.keys() != large.keys():
        raise ValueError("Different case sets")
    for k, r in large.items():
        a = small[k]
        if (
            r["test_hash"] != a["test_hash"]
            or r["attempts"][0]["prompt_hash"] != a["attempts"][0]["prompt_hash"]
        ):
            raise ValueError("Prompt mismatch for " + k)
        if len(r["attempts"]) != 1 + int(bool(r["attempts"][0]["error"])):
            raise ValueError("Retry mismatch for " + k)
        if round(sum(t["seconds"] for t in r["attempts"]), 3) != r["seconds"]:
            raise ValueError("Time mismatch for " + k)


def cascade(selected, backups, large, small):
    """Try the smaller model only after both 7B attempts fail validation."""
    index = {r["case"]: r for r in backups}
    result = []
    for row in selected:
        k = row["case"]
        if large[k]["attempts"][-1]["error"]:
            alt = index[k]
            chosen = row if small[k]["attempts"][-1]["error"] else alt
            row = chosen | dict(
                seconds=round(row["seconds"] + alt["seconds"], 3),
                calls=row["calls"] + alt["calls"],
            )
        result.append(row | dict(model="7B with 3B fallback"))
    return result


def main(root):
    small = read_log(BASE, SMALL)
    large = read_log(TRACE, LARGE)
    verify_pair(small, large)
    selected = predictions(root, [TRACE], [LARGE])
    backups = predictions(root, [BASE], [SMALL])
    combined = cascade(selected, backups, large, small)
    report = compare(root, selected, [LARGE])
    other = compare(root, combined, ["7B with 3B fallback"])
    report["fallback"] = other
    report["fallback"]["requests"] = sum(r["calls"] for r in combined)
    print(other["summary"])
    report["digest"] = next(iter(large.values()))["model_digest"]
    report["requests"] = sum(len(row["attempts"]) for row in large.values())
    print(report["model_only"], report["summary"], report["requests"])
    Path("docs/assets/scale.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
