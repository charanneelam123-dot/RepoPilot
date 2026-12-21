"""Frozen holdout. Only project metadata and test selectors drive sampling."""

import json
import re
import tempfile
import sys
from pathlib import Path
from .history import ROOT, targets, checkout, execute, download
from .file_model import digest
from .repo_trial import verify

MANIFEST = Path("bench/holdout.json")


def select():
    old = {x["case"] for x in json.loads(Path("bench/manifest.json").read_text())}
    allowed = "black scrapy thefuck tqdm fastapi youtube-dl luigi tornado cookiecutter PySnooper sanic".split()
    items = []
    seen = set()
    for p in sorted(
        ROOT.glob("projects/*/bugs/*/bug.info"),
        key=lambda p: digest("new105/" + p.relative_to(ROOT).as_posix()),
    ):
        project = p.parents[2]
        k = project.name + "/" + p.parent.name
        if k in old or project.name not in allowed:
            continue
        try:
            tests = targets(p.with_name("run_test.sh").read_text())
        except ValueError:
            continue
        meta = dict(re.findall(r'(\w+)\s*=\s*"([^"]+)"', p.read_text()))
        base, fix = meta["buggy_commit_id"], meta["fixed_commit_id"]
        test = meta["test_file"]
        if len(base) != 40 or len(fix) != 40 or base in seen or base == fix:
            continue
        if not all(
            re.fullmatch(r"[\w./-]*test[\w./-]*\.py", t.strip())
            and ".." not in t
            and not t.strip().startswith("/")
            for t in test.split(";")
        ):
            continue
        seen.add(base)
        items.append(
            dict(
                case=k,
                repo=(project / "project.info")
                .read_text()
                .split('"')[1]
                .removesuffix(".git"),
                base=base,
                fix=fix,
                test=test,
                tests=tests,
                file="",
            )
        )
        if len(items) == 105:
            break
    if len(items) != 105:
        raise ValueError(len(items))
    MANIFEST.write_text(json.dumps(items, indent=2))


def trial(x, rows):
    tests = x["tests"]
    environment = {
        "fastapi/1": "fa13",
        "fastapi/2": "fa13",
        "fastapi/8": "fa32",
        "fastapi/9": "fa30",
        "fastapi/10": "fa30",
        "fastapi/11": "fa30",
        "fastapi/16": "fa18",
        "sanic/1": "sanic11",
        "scrapy/24": "tw20ssl",
        "tornado/3": "py370",
        "black/21": "py383",
        "scrapy/11": "py383",
        "scrapy/36": "reactor",
        "scrapy/6": "tw20",
        "scrapy/13": "tw20",
    }.get(x["case"])
    if x["case"] in ("scrapy/13", "tornado/3"):
        tests = [x["test"] + "::" + name.split("::")[-1] for name in tests]
    if x["test"].endswith("/__init__.py"):
        tests = [t.replace("/__init__.py::", "/test_package_entry.py::") for t in tests]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "work"
        folder.mkdir()
        checkout(x, folder, x["case"].split("/")[0])

        if x["test"].endswith("/__init__.py"):
            original = folder / x["test"]
            original.with_name("test_package_entry.py").write_bytes(
                original.read_bytes()
            )
        fixtures = {
            "scrapy/11": "tests/sample_data/compressed/unexpected-eof.gz",
            "black/2": "tests/data/fmtonoff4.py",
            "black/5": "tests/data/function_trailing_comma.py",
        }
        if x["case"] == "black/21":
            for name in ("tests/data/expression.py", "tests/expression.py"):
                if (folder / name).exists():
                    fixtures[x["case"]] = name
        asset = fixtures.get(x["case"])
        if asset:
            repo = x["repo"].removeprefix("https://github.com/").rstrip("/")
            (folder / asset).write_bytes(
                download(f"https://raw.githubusercontent.com/{repo}/{x['fix']}/{asset}")
            )

        if asset and asset.endswith(".gz"):
            expected = asset[:-3] + "-output.txt"
            (folder / expected).write_bytes(
                download(
                    f"https://raw.githubusercontent.com/{repo}/{x['fix']}/{expected}"
                )
            )

        def run():
            return execute(folder, tests, environment)

        result = dict(case=x["case"], tests=tests, base=run(), attempts=[])
        with tempfile.TemporaryDirectory() as tmp2:
            fixed = Path(tmp2) / "work"
            fixed.mkdir()
            checkout(dict(x, base=x["fix"]), fixed, x["case"].split("/")[0])
            if x["test"].endswith("/__init__.py"):
                original = fixed / x["test"]
                original.with_name("test_package_entry.py").write_bytes(
                    original.read_bytes()
                )
            result["control"] = execute(fixed, tests, environment)
        # Report missing project symbols separately. No baseline test IDs existed.
        base, control = result["base"], result["control"]
        missing = re.search(
            r"ImportError: cannot import name '[^']+' from '[^']+' \(/tmp/work/",
            base.get("tail", ""),
        )
        if (
            base["status"] == "blocked"
            and missing
            and control["status"] == "pass"
            and control["ids"]
        ):
            return verify(folder, rows, run, result, collection=True)
        if result["base"]["status"] != "fail":
            return result | dict(status="baseline_blocked")
        if (
            result["control"]["status"] != "pass"
            or result["control"]["ids"] != result["base"]["ids"]
        ):
            return result | dict(status="control_blocked")
        return verify(folder, rows, run, result)


def main(group):
    rows = {}
    for p in sorted(Path("bench").glob("held-*.jsonl")):
        for r in map(json.loads, p.read_text().splitlines()):
            rows.setdefault(r["case"], []).append(r)
    Path("reports").mkdir(exist_ok=True)
    with open(f"reports/history-native{group}.jsonl", "w") as out:
        for x in json.loads(MANIFEST.read_text())[group::5]:
            try:
                r = trial(x, rows.get(x["case"], []))
            except Exception as e:
                r = dict(case=x["case"], status="setup_error", error=str(e)[:250])
            print(json.dumps(r), file=out, flush=True)
            print(x["case"], r["status"], flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "select":
        select()
    else:
        main(int(sys.argv[1]))
