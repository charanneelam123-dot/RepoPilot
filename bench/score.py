"""Replay recorded edits against the original module and compare parsed syntax."""

from pathlib import Path
import ast
import collections
import json
import statistics
import sys
import hashlib
import warnings
from .run import cases, MODELS, REV
from .archive import CACHE
from pilot.agent import apply_edits, Proposal
from textwrap import dedent, indent


def shape(src):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.dump(ast.parse(src))
        except (ValueError, SyntaxError, RecursionError):
            return None


def anchored(item, src):
    chunk = "\n".join([item["pre"], item["old"], item["post"]])
    if src.count(chunk) == 1:
        return chunk
    if src.count(item["old"]) == 1:
        return item["old"]
    raise ValueError("Source location not unique")


def attempt(item, src, ref, pred):
    old = item["old"]
    aligned = anchored(item, src)
    pos = len(item["pre"]) + 1 if aligned != old else 0
    assert aligned[pos : pos + len(old)] == old

    def replace(text):
        return aligned[:pos] + text + aligned[pos + len(old) :]

    control = src.replace(aligned, replace(item["new"]), 1)
    target = shape(ref)
    if not target or shape(control) != target:
        raise ValueError("Control mismatch")
    if not pred.strip():
        return "empty"
    if pred.strip() == old.strip():
        return "unchanged"
    first = next(line for line in old.splitlines() if line.strip())
    padding = first[: len(first) - len(first.lstrip(" \t"))]
    candidate = indent(dedent(pred.rstrip("\n")), padding)
    if candidate == old:
        return "unchanged"
    path = item["file"]
    s = {"context": [path], "files": {path: src}}
    # Preserve a deliberate scope change if aligning to the old block cannot parse.
    for replacement in dict.fromkeys((candidate, pred.rstrip("\n"))):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fix = apply_edits(
                    s,
                    Proposal(
                        diagnosis="Localized benchmark",
                        edits=[dict(path=path, old=aligned, new=replace(replacement))],
                    ),
                )
        except SyntaxError:
            continue
        except ValueError:
            return "rejected"
        break
    else:
        return "rejected"
    return "reference AST" if shape(fix["changes"][path]) == target else "different AST"


def get_pair(item, manifest):
    pair = []
    for side in ("base", "fix"):
        raw = (
            CACHE / (item["case"].replace("/", "-") + "-" + side + ".txt")
        ).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == manifest[side]
        pair.append(raw.decode("utf8").replace("\r\n", "\n"))
    return pair


def replay(root, rows):
    data = {x["case"]: x for x in list(cases(root))[:105]}
    hashes = {m["case"]: m for m in json.loads(Path("bench/manifest.json").read_text())}
    result = []
    for r in rows:
        item = data[r["case"]]
        assert r["exact"] == (item["new"].strip() == r["prediction"].strip())
        try:
            src, ref = get_pair(item, hashes[r["case"]])
            outcome = attempt(item, src, ref, r["prediction"])
        except (ValueError, FileNotFoundError, KeyError) as e:
            outcome = "unscored"
            print(item["case"], str(e)[:50])
        result.append(
            dict(
                case=r["case"],
                file=item["file"],
                model=r["model"],
                prediction=r["prediction"],
                seconds=r["seconds"],
                exact=r["exact"],
                outcome=outcome,
                source=item["repo"].rstrip("/") + "/commit/" + item["fix"],
                dataset=f"https://github.com/soarsmu/BugsInPy/tree/{REV}/projects/"
                + item["case"].replace("/", "/bugs/"),
            )
        )
    return result


def summarize(rows, models=MODELS):
    result = []
    for model in models:
        sample = [r for r in rows if r["model"] == model]
        if not sample:
            continue
        times = sorted(r["seconds"] for r in sample)
        result.append(
            dict(
                model=model,
                n=len(sample),
                exact=sum(r["exact"] for r in sample),
                outcomes=dict(collections.Counter(r["outcome"] for r in sample)),
                median=round(statistics.median(times), 3),
                p95=times[int(0.95 * len(times) - 0.00001)],
                total=round(sum(times), 2),
            )
        )
    return result


if __name__ == "__main__":
    logs = list(map(json.loads, Path("bench/results.jsonl").read_text().splitlines()))
    results = replay(Path(sys.argv[1]), logs)
    summary = summarize(results)
    print(summary)
    if "--partial" not in sys.argv:
        ids = {x["case"] for x in list(cases(Path(sys.argv[1])))[:105]}
        assert len(results) == 210 and {(r["case"], r["model"]) for r in results} == {
            (k, m) for k in ids for m in MODELS
        }
        Path("docs/assets/metrics.json").write_text(
            json.dumps(dict(summary=summary, rows=results), indent=2)
        )
