"""Audit a single full replay against frozen autonomous proposals."""

import json
import sys
from pathlib import Path
from collections import defaultdict
from .file_model import MODEL
from .report_trials import summarize


def report(run):
    paths = sorted(Path("reports").glob(f"history-*-{run}.jsonl"))
    data = summarize(paths)
    labels = json.loads(Path("reports/labels.json").read_text())
    proposals = defaultdict(list)
    for f in sorted(Path("bench").glob("repo-round*.jsonl")):
        for r in map(json.loads, f.read_text().splitlines()):
            proposals[r["case"]].append(r)
    if set(proposals) != set(data["cases"]) or set(labels) != set(proposals):
        raise ValueError("Incomplete inputs")
    for f in paths:
        for r in map(json.loads, f.read_text(encoding="utf8").splitlines()):
            k = r["case"]
            out = data["cases"][k]
            rows = proposals[k]
            out["first_file"] = rows[0]["path"]
            out["reference_file"] = labels[k]
            out["files"] = rows[0]["files"]
            out["selected"] = None
            attempts = r.get("attempts", [])
            if len(attempts) > len(rows):
                raise ValueError(k)
            for i, a in enumerate(attempts):
                p = rows[i]
                if (
                    a["field"] != "repository"
                    or a["model"] != MODEL
                    or p["model"] != MODEL
                    or a["path"] != p["path"]
                    or json.loads(a["prediction"]) != p["edits"]
                ):
                    raise ValueError("Unexpected candidate " + k)
                out["attempts"][i]["path"] = p["path"]
            if r["status"] == "verified":
                out["selected"] = attempts[-1]["path"]
            elif r["status"] == "unresolved" and len(rows) != len(attempts):
                raise ValueError("Missing attempt " + k)
    cases = list(data["cases"].values())
    data["first"] = sum(
        r["status"] == "verified" and len(r["attempts"]) == 1 for r in cases
    )
    data["retries"] = data["counts"].get("verified", 0) - data["first"]
    data["localized"] = sum(r["first_file"] == r["reference_file"] for r in cases)
    data["same_file_passes"] = sum(r["selected"] == r["reference_file"] for r in cases)
    return data


if __name__ == "__main__":
    d = report(sys.argv[1])
    print({k: v for k, v in d.items() if k != "cases"})
    print([k for k, v in d["cases"].items() if v["status"] != "verified"])
    Path("reports/repository.json").write_text(json.dumps(d, indent=2))
