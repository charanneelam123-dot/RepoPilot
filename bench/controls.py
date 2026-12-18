"""Repeat the unchanged seven Docker probes on model-only and selected edits."""

import json
import sys
from pathlib import Path
from textwrap import dedent, indent
from .behavior import CASES, evaluate
from .stress import stress
from .score import get_pair
from .run import cases, MODELS


def main(root):
    items = {x["case"]: x for x in list(cases(root))[:105]}
    hashes = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
    rows = {
        (r["case"], r["model"]): r
        for r in json.loads(Path("docs/assets/comparison.json").read_text())["rows"]
    }
    report = {}
    for key in CASES:
        item = items[key]
        src, ref = get_pair(item, hashes[key])
        entry = dict(base=evaluate(key, src), fix=evaluate(key, ref))
        assert entry == dict(base="failed", fix="passed"), (key, entry)
        assert stress(key, ref) == "passed", key
        pos = sum(map(len, src.splitlines(keepends=True)[: item["line"] - 1]))
        old = item["old"]
        assert src[pos : pos + len(old)] == old
        for model in MODELS:
            r = rows[key, model]
            for field in ("raw", "prediction"):
                pred = r[field]
                replacement = indent(
                    dedent(pred.rstrip("\n")), old[: len(old) - len(old.lstrip(" \t"))]
                )
                code = src[:pos] + replacement + src[pos + len(old) :]
                entry[model + " " + field] = (
                    evaluate(key, code) if pred.strip() else "empty"
                )
                if entry[model + " " + field] == "passed":
                    entry[model + " " + field + " extra"] = stress(key, code)
        print(key, json.dumps(entry), flush=True)
        report[key] = entry
    Path("controls.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
