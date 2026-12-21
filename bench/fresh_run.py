"""Provision from dependency metadata and run paired controls before every attempt."""

import json
import re
import sys
import tempfile
from pathlib import Path
from .fresh import MANIFEST
from .history import ROOT, checkout, execute
from .repo_trial import verify


def dependencies(x):
    project, num = x["case"].split("/")
    path = ROOT / "projects" / project / "bugs" / num / "requirements.txt"
    if not path.exists():
        return ""
    data = path.read_bytes()
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return data.decode(encoding, errors="replace").lower()


def profiles(folder, requirements):
    if "httpx==0.9.3" in requirements:
        yield "async09"
    yield "default"
    if "pytest==3." in requirements:
        yield "httpold"
        yield "pytest36"
    if (folder / "sanic").exists():
        yield "sanic11"
        yield "clean"
    if (folder / "httpie").exists():
        yield "clean"
    if "keras-applications" in requirements:
        yield "legacykeras"
    meta = folder / "pyproject.toml"
    if meta.exists():
        requirements += "\n" + meta.read_text(errors="replace")
    for trigger, choices in [
        ("starlette", ["fa13", "forms", "fa32", "fa30", "fa18", "legacy"]),
        ("twisted", ["tw20", "reactor", "tw20ssl"]),
        ("httptools", ["sanic11", "sanic"]),
        ("pytest", ["oldpytest"]),
        ("requests", ["httpie"]),
    ]:
        if trigger in requirements:
            yield from choices
    yield "clean"


def selectors(x):
    paths = x["test"].split(";")
    out = []
    for name in x["tests"]:
        path, _, tail = name.partition("::")
        if path not in paths:
            dotted = name.replace(".py::", ".").replace("::", ".").replace("/", ".")
            for f in paths:
                prefix = f[:-3].replace("/", ".") + "."
                if dotted.startswith(prefix):
                    name = f + "::" + dotted[len(prefix) :].replace(".", "::")
                    break
        out.append(name)
    return out


def trial(x, rows, req):
    tests = selectors(x)
    project = x["case"].split("/")[0]
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        original, fixed = Path(a) / "work", Path(b) / "work"
        for folder, revision in [(original, x["base"]), (fixed, x["fix"])]:
            folder.mkdir()
            checkout(dict(x, base=revision), folder, project)
        # Restore upstream test data missing from the buggy checkout only.
        import shutil

        fixtures = []
        for file in fixed.rglob("*"):
            rel = file.relative_to(fixed)
            if (
                not file.is_file()
                or rel.parts[0] not in {"test", "tests"}
                or (original / rel).exists()
            ):
                continue
            if (
                file.suffix in {".pyc", ".so", ".sh"}
                or (file.suffix == ".py" and "data" not in rel.parts)
            ) or file.stat().st_size > 2000000:
                continue
            if not set(rel.parts) & {
                "fixtures",
                "data",
                "sample_data",
                "samples",
                "assets",
            }:
                continue
            (original / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, original / rel)
            fixtures.append(rel.as_posix())
        result = dict(
            tests=tests,
            attempts=[],
            environments=[],
            fixtures=fixtures,
            status="control_blocked",
        )
        for env in dict.fromkeys(profiles(original, req)):

            def run(folder=original, profile=env):
                return execute(folder, tests, None if profile == "default" else profile)

            ctrl = run(fixed)
            result["environments"].append(
                dict(
                    profile=env,
                    control=ctrl["status"],
                    diagnostic=ctrl["tail"][-1000:] if ctrl["status"] != "pass" else "",
                )
            )
            if ctrl["status"] != "pass" or not ctrl["ids"]:
                if "base" not in result:
                    result["control"] = ctrl
                continue
            base = run()
            result["environments"][-1]["base"] = base["status"]
            result.update(
                control=ctrl, base=base, status="baseline_blocked", profile=env
            )
            if base["status"] == "pass":
                return result
            if base["status"] == "fail" and base["ids"] == ctrl["ids"]:
                return verify(original, rows, run, result)
            if base["status"] == "blocked" and re.search(
                r"ImportError: cannot import name .* from .* \(/tmp/work/",
                base.get("tail", ""),
            ):
                return verify(original, rows, run, result, collection=True)
        if "base" not in result:
            result["base"] = execute(original, tests)
        return result


def main(i):
    proposals = {}
    for p in sorted(Path("bench").glob("newset-*.jsonl")):
        for row in map(json.loads, p.read_text().splitlines()):
            proposals.setdefault(row["case"], []).append(row)
    groups = [[], []]
    for x in json.loads(MANIFEST.read_text()):
        req = dependencies(x)
        groups[int("tensorflow==" in req)].append((x, req))
    with open(f"reports/history-native{i}.jsonl", "w") as out:
        for x, req in groups[int(i >= 5)][i % 5 :: 5]:
            k = x["case"]
            try:
                r = trial(x, proposals.get(k, []), req)
            except Exception as exc:
                r = dict(status="setup_error", error=str(exc)[:250])
            print(json.dumps(dict(case=k, **r)), file=out, flush=True)
            print(k, r["status"], flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]))
