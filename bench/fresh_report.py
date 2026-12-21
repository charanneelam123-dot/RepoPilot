from pathlib import Path
import json
import collections
from .fresh_agent import logs, ITEMS
import sys


def summarize(run):
    data = logs(run)
    cases = {}
    expected = {x["case"] for x in ITEMS}
    assert len(expected) == 105 and set(data) == expected
    for k, r in data.items():
        status = r["status"]
        base = r.get("base", {})
        control = r.get("control", {})
        attempts = r.get("attempts", [])
        if status in ("verified", "collection_repaired"):
            a = attempts[-1]
            assert a["status"] == control["status"] == "pass"
            assert a["ids"] and a["ids"] == control["ids"]
            assert all(
                p["field"] == "repository" and p["model"] == "gpt-6.3-astra"
                for p in attempts
            )
            if status == "verified":
                assert base["status"] == "fail" and base["ids"] == a["ids"]
            else:
                assert (
                    base["status"] == "blocked"
                    and "ImportError: cannot import name" in base["tail"]
                )
        cases[k] = dict(
            status=status,
            base=base.get("status"),
            control=control.get("status"),
            selectors=r.get("tests"),
            environments=r.get("environments", []),
            profile=r.get("profile"),
            fixtures=r.get("fixtures", []),
            baseline_ids=base.get("ids", []),
            control_ids=control.get("ids", []),
            attempts=[
                dict(
                    ids=a.get("ids", []),
                    files=a.get("paths", [a["path"]]),
                    status=a["status"],
                )
                for a in attempts
            ],
        )
    return dict(
        run=run,
        counts=dict(collections.Counter(r["status"] for r in cases.values())),
        cases=cases,
    )


if __name__ == "__main__":
    d = summarize(sys.argv[1])
    print(d["counts"])
    Path("docs/assets/fresh.json").write_text(json.dumps(d, indent=2))
