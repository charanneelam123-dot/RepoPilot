"""Check consistency of RepoPilot's published replay. Standard library only."""
import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def load():
    def read(path):
        return json.loads((ROOT / path).read_text(encoding="utf8"), object_pairs_hook=unique)

    return read("bench/fresh.json"), read("docs/assets/fresh.json")


def audit(manifest, evidence):
    cases = evidence["cases"]
    expected = {x["case"]: x for x in manifest}
    if len(manifest) != 105 or len(expected) != 105 or cases.keys() != expected.keys():
        raise ValueError("expected the same 105 distinct cases")
    counts = Counter()
    matched = 0
    for key, row in cases.items():
        def require(condition, message):
            if not condition:
                raise ValueError(f"{key}: {message}")

        require(row["selectors"] == expected[key]["tests"], "test selectors changed")
        require(row["control"] == "pass", "maintainer control did not pass")
        ids = row["control_ids"]
        require(isinstance(ids, list) and ids and all(isinstance(x, str) and x.strip() for x in ids)
                and len(ids) == len(set(ids)), "missing or duplicate test IDs")
        base = row["base"]
        attempts = row["attempts"]
        if base == "pass":
            require(not attempts, "unexpected patch for passing baseline")
            status = "baseline_blocked"
        else:
            require(attempts and attempts[-1]["status"] == "pass", "no passing patch")
            patch = attempts[-1]
            require(patch["ids"] == ids and patch["files"], "patch evidence mismatch")
            if base == "blocked":
                require(row["baseline_ids"] == [], "unexpected IDs for import recovery")
                status = "collection_repaired"
            else:
                require(base == "fail" and row["baseline_ids"] == ids, "baseline mismatch")
                status = "verified"
                matched += len(ids)
        require(row["status"] == status, "incorrect classification")
        counts[status] += 1
    if dict(counts) != evidence["counts"]:
        raise ValueError("published totals differ from the cases")
    return dict(run=evidence["run"], total=len(cases), matched_ids=matched, **counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--case", help="print one record after checking the full set")
    args = parser.parse_args()
    try:
        manifest, evidence = load()
        result = audit(manifest, evidence)
        if args.case:
            if args.case not in evidence["cases"]:
                parser.error("unknown case")
            result = evidence["cases"][args.case]
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        parser.error(str(exc))
    if args.json or args.case:
        print(json.dumps(result, indent=2))
    else:
        print("Saved evidence only (no tests executed)")
        print("{verified}/{total} verified | {matched_ids} matched test IDs".format(**result))
        print("{baseline_blocked} already passing | {collection_repaired} import recoveries".format(**result))


if __name__ == "__main__":
    main()
