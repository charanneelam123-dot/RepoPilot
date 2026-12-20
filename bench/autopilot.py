"""Run discovery, patching and Docker feedback on a disposable public checkout."""

import argparse
import json
import tempfile
import shutil
from pathlib import Path
from .history import execute
from .repo_model import agent, is_code, MODEL
from .repo_trial import verify


def repair(folder, tests, issue, limit=3):
    def run():
        return execute(folder, tests)

    base = run()
    result = dict(base=base, attempts=[])
    if base["status"] != "fail" or not base["ids"]:
        return result | dict(status="not_reproduced")
    files = {
        p.relative_to(folder).as_posix(): p.read_text(encoding="utf8", errors="replace")
        for p in folder.rglob("*.py")
        if p.is_file() and is_code(p.relative_to(folder).as_posix())
    }
    task = dict(issue=issue, tests=tests, failure=base["tail"], failed=[])
    for _ in range(limit):
        proposal = agent(files, json.dumps(task))
        outcome = verify(folder, [dict(model=MODEL, **proposal)], run, result)
        last = result["attempts"][-1]
        last["trace"] = proposal["trace"]
        if outcome["status"] == "verified":
            return outcome
        task["failed"].append([last["path"], last["prediction"], last["tail"]])
    return result | dict(status="unresolved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("issue")
    parser.add_argument("tests", nargs="+")
    args = parser.parse_args()

    def exclude(directory, names):
        return [
            n
            for n in names
            if n.startswith(".")
            or n in ("venv", "__pycache__", "node_modules")
            or (Path(directory) / n).is_symlink()
        ]

    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        shutil.copytree(args.checkout, dest, ignore=exclude)
        print(json.dumps(repair(dest, args.tests, args.issue), indent=2))
