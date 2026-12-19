"""Publish only case IDs, test IDs and the evidence needed to audit the trial."""

from pathlib import Path
from collections import Counter
import json
import sys
from .history import group, NATIVE


def attribution(attempts):
    """Only attribute a win to a model if it preceded every rule."""
    rule = False
    for attempt in attempts:
        field = attempt["field"]
        if field in ("mutation", "search", "prediction"):
            rule = True
        elif field not in ("raw", "revision", "file_model", "repository") or rule:
            raise ValueError("Expected model candidates before rules")
    return "rules" if rule else "model"


def summarize(streams):
    expected = {r["case"] for r in json.loads(Path("bench/manifest.json").read_text())}
    records = {}
    runs = {stream.stem.split("-")[-1] for stream in streams}
    if len(runs) != 1 or not next(iter(runs)).isdigit():
        raise ValueError("Require one consistent workflow run")
    for stream in streams:
        for line in stream.read_text(encoding="utf8").splitlines():
            r = json.loads(line)
            key = r["case"]
            if (
                key in records
                or key not in expected
                or not stream.name.startswith(
                    "history-" + NATIVE.get(key, group(key.split("/")[0])) + "-"
                )
            ):
                raise ValueError(key)
            status = r["status"]
            attempts = r.get("attempts", [])
            base = r.get("base", {})
            control = r.get("control", {})
            if status in ("verified", "unresolved"):
                if not (
                    base.get("status") == "fail"
                    and control.get("status") == "pass"
                    and base["ids"]
                    and base["ids"] == control["ids"]
                ):
                    raise ValueError("Missing positive and negative controls " + key)
                wins = [
                    a
                    for a in attempts
                    if a["status"] == "pass" and a["ids"] == base["ids"]
                ]
                if bool(wins) != (status == "verified") or (
                    wins and wins != attempts[-1:]
                ):
                    raise ValueError("Incorrect verdict " + key)
            records[key] = dict(
                status=status,
                winner=attribution(attempts) if status == "verified" else None,
                edit=attempts[-1]["prediction"] if status == "verified" else None,
                selectors=r.get("tests", []),
                baseline=base.get("status"),
                maintainer=control.get("status"),
                tests=base.get("ids", []),
                attempts=[
                    {k: a[k] for k in ("model", "field", "status", "ids")}
                    for a in attempts
                ],
            )
    if len(records) != 105 or set(records) != expected:
        raise ValueError("Incomplete set of 105 cases")
    return dict(
        run=next(iter(runs)),
        counts=dict(Counter(x["status"] for x in records.values())),
        sources=dict(Counter(x["winner"] for x in records.values() if x["winner"])),
        cases=records,
    )


def file_metrics(data):
    from .file_model import MODEL

    first = 0
    for case in data["cases"].values():
        for attempt in case["attempts"]:
            if attempt["field"] != "file_model" or attempt["model"] != MODEL:
                raise ValueError("Unexpected candidate in file-level report")
        if case["status"] == "verified" and len(case["attempts"]) == 1:
            first += 1
    return dict(first=first, retries=data["counts"].get("verified", 0) - first)


if __name__ == "__main__":
    file_only = "--file-only" in sys.argv
    data = summarize([Path(p) for p in sys.argv[1:] if p != "--file-only"])
    if file_only:
        data.update(file_metrics(data))
        print(data["first"], data["retries"])
    print(data["counts"])
    Path(
        "docs/assets/trials.json" if file_only else "docs/assets/localized.json"
    ).write_text(json.dumps(data, indent=2), encoding="utf8")
