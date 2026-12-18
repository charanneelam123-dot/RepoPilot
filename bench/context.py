"""Fetch historical regression test functions, never the corrected implementation."""

import ast
import hashlib
import json
import re
import sys
import warnings
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from .run import cases

ROOT = Path("reports/regressions")


def extract(case, root):
    project, bug = case["case"].split("/")
    script = (root / "projects" / project / "bugs" / bug / "run_test.sh").read_text(
        encoding="utf8"
    )
    names = re.findall(r"(?:[:. ])(test\w+)\b(?!\.py)", script)
    if not names:
        names = re.findall(r"\btest\w+", script)
    text = ""
    digest = None
    repo = case["repo"].removeprefix("https://github.com/").rstrip("/")
    path = case["test"].split(";")[0].strip()
    if (
        not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
        or not re.fullmatch(r"[\w/.-]+\.py", path)
        or path == case["file"]
        or "test" not in path.lower()
    ):
        return dict(name=" ".join(names), test="", digest=None)
    dest = ROOT / (project + "-" + bug + ".txt")
    if not dest.exists():
        url = (
            "https://raw.githubusercontent.com/" + repo + "/" + case["fix"] + "/" + path
        )
        for i in range(3):
            try:
                dest.write_bytes(httpx.get(url, timeout=25).raise_for_status().content)
                break
            except httpx.HTTPError:
                if i == 2:
                    raise
                time.sleep(2**i)
    data = dest.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    lines = data.decode("utf8", errors="replace").splitlines()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            tree = ast.parse("\n".join(lines))
        except SyntaxError:
            return dict(name=" ".join(names), test="", digest=digest)
    selected = {
        child
        for cls in tree.body
        if isinstance(cls, ast.ClassDef) and cls.name in script
        for child in cls.body
    }
    if not any(getattr(n, "name", None) in names for n in selected):
        selected = set()
    for n in ast.walk(tree):
        if selected and n not in selected:
            continue
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names:
            fragment = "\n".join(
                lines[
                    min(
                        n.lineno - 1,
                        min([d.lineno for d in n.decorator_list] or [n.lineno]) - 1,
                    ) : n.end_lineno
                ]
            )
            text += fragment + "\n"
            if len(text) > 1600:
                break
    return dict(name=" ".join(names)[:240], test=text[:1800], digest=digest)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    ROOT.mkdir(exist_ok=True, parents=True)
    items = list(cases(root))[:105]
    with ThreadPoolExecutor(5) as pool:
        ctx = dict(
            zip([x["case"] for x in items], pool.map(lambda x: extract(x, root), items))
        )
    Path("reports/context.json").write_text(json.dumps(ctx))
    print(len(ctx), sum(bool(c["test"]) for c in ctx.values()))
