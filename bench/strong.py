"""Paired 14B evaluation. Select proposals before reading any scoring outcomes."""

import json
import sys
from pathlib import Path

from .comparison import compare, predictions
from .scale import BASE, SMALL, LARGE, TRACE, read_log, verify_pair

MODEL = "qwen2.5-coder:14b"
LOG = Path("bench/qwen14.jsonl")
CHAIN = "14B with 7B and 3B fallback"


def fallback(pool, traces):
    """Use the first proposal that passes static checks; preserve 14B if none do."""
    result = []
    for case in traces[MODEL]:
        calls = 0
        seconds = 0.0
        selected = MODEL
        for name in (MODEL, LARGE, SMALL):
            candidate = traces[name][case]
            calls += len(candidate["attempts"])
            seconds += candidate["seconds"]
            if not candidate["attempts"][-1]["error"]:
                selected = name
                break
        row = pool[selected, case]
        result.append(
            row
            | dict(
                model=CHAIN,
                calls=calls,
                seconds=round(seconds, 3),
                method=selected + " / " + row["method"],
            )
        )
    return result


def main(root):
    models = [MODEL, LARGE, SMALL]
    paths = [LOG, TRACE, BASE]
    traces = {m: read_log(p, m) for m, p in zip(models, paths, strict=True)}
    for name in models[1:]:
        verify_pair(traces[name], traces[MODEL])
    rows = predictions(root, paths, models)
    pool = {(r["model"], r["case"]): r for r in rows}
    chosen = [r for r in rows if r["model"] == MODEL] + fallback(pool, traces)
    report = compare(root, chosen, [MODEL, CHAIN])
    report["requests"] = {
        m: sum(r["calls"] for r in chosen if r["model"] == m) for m in (MODEL, CHAIN)
    }
    report["digest"] = next(iter(traces[MODEL].values()))["model_digest"]
    print(report["model_only"], report["summary"], report["requests"])
    Path("docs/assets/strong.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
