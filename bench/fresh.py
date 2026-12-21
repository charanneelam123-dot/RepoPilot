"""Frozen holdout. Only project metadata and test selectors drive sampling."""

import json
import re
from pathlib import Path
from .history import ROOT, targets
from .file_model import digest

MANIFEST = Path("bench/fresh.json")


def select():
    old = {x["case"] for x in json.loads(Path("bench/manifest.json").read_text())}
    old.update(x["case"] for x in json.loads(Path("bench/holdout.json").read_text()))
    allowed = "ansible httpie keras black scrapy thefuck tqdm fastapi youtube-dl luigi tornado cookiecutter PySnooper sanic".split()
    items = []
    seen = {r["base"] for r in json.loads(Path("bench/holdout.json").read_text())}
    for k in old:
        project, num = k.split("/")
        text = (ROOT / "projects" / project / "bugs" / num / "bug.info").read_text()
        seen.update(re.findall(r'commit_id\s*=\s*"([^"]+)"', text))
    for p in sorted(
        ROOT.glob("projects/*/bugs/*/bug.info"),
        key=lambda p: digest("third105/" + p.relative_to(ROOT).as_posix()),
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
        if (
            len(base) != 40
            or len(fix) != 40
            or base in seen
            or fix in seen
            or base == fix
        ):
            continue
        if not all(
            re.fullmatch(r"[\w./-]*test[\w./-]*\.py", t.strip())
            and ".." not in t
            and not t.strip().startswith("/")
            for t in test.split(";")
        ):
            continue
        seen.update([base, fix])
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


if __name__ == "__main__":
    select()
