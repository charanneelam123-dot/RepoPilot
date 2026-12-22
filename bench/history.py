"""Replay pinned, named upstream tests against frozen automated candidates."""

from pathlib import Path
import sys
import json
import re
import subprocess
import tempfile
import tarfile
import shutil
import uuid
from textwrap import indent, dedent
from collections import Counter
import httpx
from .archive import fetch
from .run import cases
from .score import get_pair
from .strong import MODEL
from .context import extract, ROOT as TEST_CACHE
from pilot.mutations import propose
from pilot.search import variants
from pilot.localized import check
from itertools import chain
from .scale import LARGE, SMALL

ROOT = Path("reports/data")
BOOT = """import os,sys,shutil,subprocess
def stage(a,b):
    if a.endswith('.so'):
        os.symlink(a,b)
    else:
        shutil.copyfile(a,b)
shutil.copytree('/src','/tmp/work',copy_function=stage)
os.chdir('/tmp/work')
if os.path.isdir('httpie'):
    import http.server,threading
    class LocalGet(http.server.BaseHTTPRequestHandler):
        protocol_version="HTTP/1.1"
        def do_GET(self):
            self.send_response(200 if self.path=='/get' else 404)
            self.send_header("Content-Length","0")
            self.end_headers()
    server=http.server.HTTPServer(('127.0.0.1',80),LocalGet)
    threading.Thread(target=server.serve_forever,daemon=True).start()
python = os.environ.get("TRIAL_PYTHON", sys.executable)
args = sys.argv[1:]
# Some upstream unittest manifests explicitly invoke private helpers alongside
# normal tests. Require those calls to succeed, but never score them as tests.
helpers = [a for a in args if a.count("::") == 2 and a.split("::")[-1].startswith("_")]
helper_failed = False
if helpers:
    tests = [a for a in args if a not in helpers]
    for helper in helpers:
        path, cls, method = helper.split("::")
        if not path.endswith(".py") or not any(t.startswith(path+"::"+cls+"::test") for t in tests):
            sys.exit(4)
        target = ".".join([path[:-3].replace("/", "."), cls, method])
        if subprocess.call([python, "-B", "-m", "unittest", "-q", target]):
            helper_failed = True
    args = tests
rc = subprocess.call([python,'-B','-m','pytest','-v','--tb=short','-o','addopts=','--disable-warnings','-rs','-p','no:cacheprovider',*args])
# Only a named pytest failure can establish the baseline. A broken helper
# blocks an otherwise passing patch or control.
sys.exit(4 if helper_failed and rc == 0 else rc)
"""


NATIVE = {
    f"pandas/{n}": f"native{i%5}"
    for i, n in enumerate([106, 61, 126, 144, 56, 150, 143, 135, 11, 69, 140, 48, 152])
}


def group(project):
    if project in ("pandas", "matplotlib"):
        return "data"
    if project in ("keras", "spacy"):
        return "ml"
    return "core"


def targets(script):
    result = []
    for line in script.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name = line.split()[-1]
        if (
            not re.fullmatch(r"[\w./:\[\]-]+", name)
            or name.startswith(("/", "-"))
            or ".." in name
        ):
            raise ValueError("unsupported test selector")
        if "unittest" in line:
            parts = name.split(".")
            name = "/".join(parts[:-2]) + ".py::" + "::".join(parts[-2:])
        if ".py::" not in name:
            raise ValueError("missing test name")
        result.append(name)
    if not result:
        raise ValueError("no tests")
    return list(dict.fromkeys(result))


def download(url):
    r = httpx.get(url, follow_redirects=True, timeout=45)
    r.raise_for_status()
    return r.content


def checkout(x, folder, project):
    repo = x["repo"].removeprefix("https://github.com/").rstrip("/")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not all(
        re.fullmatch("[a-f0-9]{7,40}", x[k]) for k in ["base", "fix"]
    ):
        raise ValueError("bad source")
    native = x["case"] in NATIVE
    if native or project not in ("pandas", "matplotlib", "spacy"):
        revision = x["fix"] if native else x["base"]
        archive = folder.parent / "src.tar.gz"
        archive.write_bytes(
            download(f"https://codeload.github.com/{repo}/tar.gz/{revision}")
        )
        links = []
        with tarfile.open(archive) as tar:
            for member in tar:
                if member.isdir():
                    rel = Path(*Path(member.name).parts[1:])
                    if (
                        rel.parts
                        and not rel.is_absolute()
                        and not any(
                            part.startswith(".") or ":" in part for part in rel.parts
                        )
                    ):
                        (folder / rel).mkdir(exist_ok=True, parents=True)
                    continue
                if member.issym() and member.name.endswith(".py"):
                    links.append((Path(*Path(member.name).parts[1:]), member.linkname))
                if not member.isfile() or member.size > 8000000:
                    continue
                path = Path(*Path(member.name).parts[1:])
                if (
                    not path.parts
                    or path.is_absolute()
                    or ".." in path.parts
                    or any(p.startswith(".") for p in path.parts)
                ):
                    continue
                dest = folder / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out)
        for rel, link in links:
            dest = (folder / rel).resolve()
            target = (dest.parent / link).resolve()
            if (
                dest.is_relative_to(folder.resolve())
                and target.is_relative_to(folder.resolve())
                and target.suffix == ".py"
                and target.is_file()
                and not dest.exists()
            ):
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(target, dest)
    else:
        package = project
        lib = (
            "/usr/local/lib/python3.7/site-packages"
            if project == "spacy"
            else "/usr/local/lib/python3.8/site-packages"
        )
        if x["case"] in {
            "pandas/4",
            "pandas/33",
            "pandas/48",
            "pandas/56",
            "pandas/61",
        }:
            lib = "/opt/pd11"
        if x["case"] in {
            "pandas/140",
            "pandas/152",
            "pandas/106",
            "pandas/126",
            "pandas/135",
            "pandas/150",
            "pandas/144",
        }:
            lib = "/opt/pd100"
        if x["case"] in {
            "pandas/56",
            "pandas/61",
            "pandas/10",
            "pandas/11",
            "pandas/143",
            "pandas/48",
            "pandas/69",
        }:
            lib = "/opt/pd110"
        if x["case"] in {
            "pandas/163",
            "pandas/150",
            "pandas/144",
            "pandas/140",
            "pandas/152",
        }:
            lib = "/opt/pd025"
        if x["case"] in {"pandas/126", "pandas/135", "pandas/106"}:
            lib = "/opt/pd025"
        dest = folder / ("lib" if project == "matplotlib" else "") / package
        dest.parent.mkdir(parents=True, exist_ok=True)
        with (dest.parent / "package.tar").open("wb") as stream:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network=none",
                    "history",
                    "tar",
                    "-c",
                    "-C",
                    lib,
                    package,
                ],
                stdout=stream,
                check=True,
            )
        with tarfile.open(dest.parent / "package.tar") as tar:
            tar.extractall(dest.parent, filter="data")
        (dest.parent / "package.tar").unlink()
        if project == "matplotlib":
            (dest / "tests" / "baseline_images").mkdir(exist_ok=True)
    if (
        not native
        and project == "pandas"
        and x["case"]
        in {
            "pandas/" + str(n)
            for n in (
                106,
                61,
                116,
                126,
                144,
                56,
                150,
                143,
                76,
                135,
                11,
                69,
                140,
                48,
                152,
            )
        }
    ):
        archive = folder.parent / "pandas.tar.gz"
        archive.write_bytes(
            download(f"https://codeload.github.com/{repo}/tar.gz/{x['fix']}")
        )
        with tarfile.open(archive) as tar:
            for member in tar:
                parts = Path(member.name).parts[1:]
                if (
                    not member.isfile()
                    or not parts
                    or parts[0] != "pandas"
                    or ".." in parts
                    or member.size > 8000000
                ):
                    continue
                rel = Path(*parts)
                if rel.as_posix() == x["file"] or rel.name == "_version.py":
                    continue
                if "data" not in parts and (
                    x["case"] in ("pandas/116", "pandas/76")
                    or parts[1]
                    not in (
                        "core",
                        "compat",
                        "util",
                        "tests",
                        "_config",
                        "_typing.py",
                        "io",
                        "plotting",
                        "tseries",
                        "api",
                        "errors",
                        "testing.py",
                        "_testing.py",
                    )
                ):
                    continue
                if x["case"] in (
                    "pandas/61",
                    "pandas/56",
                    "pandas/69",
                    "pandas/48",
                    "pandas/143",
                    "pandas/11",
                ) and parts[1] not in ("tests", "core", "io", "plotting", "tseries"):
                    continue
                if rel.suffix != ".py" and "data" not in parts:
                    continue
                dest = folder / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out)
    if project == "black" and not (folder / "_black_version.py").exists():
        (folder / "_black_version.py").write_text("version = '0+" + x["base"][:8] + "'")
    if project == "cookiecutter" and x["case"] == "cookiecutter/1":
        asset = "tests/test-generate-context/non_ascii.json"
        (folder / asset).parent.mkdir(parents=True, exist_ok=True)
        (folder / asset).write_bytes(
            download(f"https://raw.githubusercontent.com/{repo}/{x['fix']}/{asset}")
        )
    for path in x["test"].split(";"):
        path = path.strip()
        if (
            not re.fullmatch(r"[\w./-]+", path)
            or path.startswith("/")
            or ".." in path
            or "test" not in path
            or path == x["file"]
        ):
            raise ValueError("test path")
        dest = folder / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(
            download(f"https://raw.githubusercontent.com/{repo}/{x['fix']}/{path}")
        )


def execute(folder, tests, environment=None):
    extra = ""
    if (folder / "thefuck").exists():
        extra = ":/opt/oldpytest"
    if (folder / "fastapi").exists():
        extra = ":/opt/legacy" if "bearer" in tests[0] else ":/opt/forms"
    if (folder / "httpie").exists():
        extra = ":/opt/httpie"
    if (folder / "sanic").exists():
        extra = ":/opt/sanic"
    if environment:
        extra = ":/opt/" + environment
    name = "trial-" + uuid.uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        *(["--add-host=httpbin.org:127.0.0.1"] if extra == ":/opt/httpie" else []),
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--read-only",
        "--user=65534:65534",
        "--cpus=1",
        "--memory=2g",
        "--pids-limit=160",
        "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=900m,mode=1777"
        if (folder / "cookiecutter").exists()
        else "--tmpfs=/tmp:rw,nosuid,size=900m,mode=1777",
        "-v",
        str(folder.resolve()) + ":/src:ro",
        "-e",
        "HOME=/tmp",
        "-e",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1"
        if extra
        in (
            ":/opt/pytest32",
            ":/opt/httpold",
            ":/opt/oldpytest",
            ":/opt/httpie",
            ":/opt/sanic",
        )
        else "PYTEST_ADDOPTS=",
        "-e",
        "PYTHONPATH=/tmp/work/lib:/tmp/work:/tmp/work/test:/tmp/work/src" + extra,
        "-e",
        "SETUPTOOLS_USE_DISTUTILS=stdlib",
        "-e",
        "MPLBACKEND=Agg",
        *(
            ["-e", "LC_ALL=C", "-e", "PYTHONUTF8=0", "-e", "PYTHONCOERCECLOCALE=0"]
            if (folder / "cookiecutter").exists() or (folder / "pysnooper").exists()
            else []
        ),
        *(["-e", "TRIAL_PYTHON=/opt/pytest32/bin/python"] if environment == "pytest32" else []),
        "history-py370"
        if (folder / "tornado").exists() and environment == "py370"
        else "history-py383"
        if environment == "py383"
        else "history",
        "python",
        "-I",
        "-c",
        BOOT,
        *(["--assert=plain"] if environment == "pytest32" else []),
        *(["-p", "pytest_mock"] if extra == ":/opt/oldpytest" else []),
        *tests,
    ]
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=75
        )
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return dict(status="timeout", ids=[])
    log = proc.stdout.decode(errors="replace")
    results = re.findall(
        r"^(\S+\.py::.+?) (PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)\b", log, re.M
    )
    # A failure can also trigger a teardown error for the same pytest ID.
    failed = {k for k, v in results if v == "FAILED"}
    if proc.returncode == 1:
        results = [(k, v) for k, v in results if v != "ERROR" or k not in failed]
    ids = sorted(k for k, v in results)
    states = {v for k, v in results}
    status = "blocked"
    if ids and proc.returncode == 0 and states == {"PASSED"}:
        status = "pass"
    if (
        ids
        and proc.returncode == 1
        and "FAILED" in states
        and states <= {"PASSED", "FAILED"}
    ):
        status = "fail"
    failure = log.split(" FAILURES ", 1)[-1].split(" Captured ", 1)[0]
    return dict(
        status=status,
        ids=ids,
        tail=failure[-3500:] if status == "fail" else log[-1600:],
    )


def candidates(key, rows):
    for model in (MODEL, LARGE, SMALL):
        yield model, "raw", rows[key, model]["raw"]
    for row in rows.get((key, "revisions"), []):
        yield row["model"], "revision", row["prediction"]
    for model in (MODEL, LARGE, SMALL):
        yield model, "prediction", rows[key, model]["prediction"]


def suspicious(old, value):
    """Conservative screen for prompt leakage and brittle shortcuts."""
    patterns = (
        r"</?bug>|~~~|[\x60]{3}",
        r"\brange\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)",
        r"\bpytest\.(skip|xfail)\(",
        r"def\s+\w+\(.*=\s*time\.time\(\)",
    )
    if any(set(re.findall(p, value)) - set(re.findall(p, old)) for p in patterns):
        return True
    before, after = old.strip(), value.strip()
    if re.fullmatch(r"return \w+", after) and (
        before.startswith("return " + after.split()[1] + ",")
        or ("to_bytes(" in before and "to_unicode(" in before)
    ):
        return True
    if re.fullmatch(r".+ = (True|False)", before) and after == before.rsplit(" ", 1)[
        0
    ] + (" False" if before.endswith("True") else " True"):
        return True
    return before.startswith("else ") and after == "else 0)"


def file_trial(src, proposals, run, result):
    from .file_model import apply, digest

    for proposal in proposals:
        if proposal["source_hash"] != digest(src):
            raise ValueError("source mismatch")
        edits = proposal["edits"]
        if not edits:
            continue
        updated = apply(src, edits)
        outcome = run(updated)
        result["attempts"].append(
            dict(
                model=proposal["model"],
                field="file_model",
                prediction=json.dumps(edits),
                **outcome,
            )
        )
        if outcome["status"] == "pass" and outcome["ids"] == result["base"]["ids"]:
            return result | dict(status="verified")
    return result | dict(status="unresolved")


def trial(x, manifest, rows, file_only=False):
    key = x["case"]
    project, number = key.split("/")
    names = targets(
        (ROOT / "projects" / project / "bugs" / number / "run_test.sh").read_text()
    )
    fetch(x)
    src, ref = get_pair(x, manifest)
    start = sum(map(len, src.splitlines(keepends=True)[: x["line"] - 1]))
    old = x["old"]
    if src[start : start + len(old)] != old:
        raise ValueError("position")
    result = dict(tests=names, attempts=[])
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "work"
        folder.mkdir()
        checkout(x, folder, project)
        module = folder / x["file"]
        module.parent.mkdir(parents=True, exist_ok=True)

        if key in NATIVE:
            from .native import compile_extensions

            module.write_text(src)
            compile_extensions(folder)

        def run(text):
            module.write_text(text)
            return execute(folder, names)

        base = result["base"] = run(src)
        if base["status"] != "fail":
            return result | dict(status="baseline_" + base["status"])
        fixed = result["control"] = run(ref)
        if fixed["status"] != "pass" or fixed["ids"] != base["ids"]:
            return result | dict(status="control_blocked")
        if file_only == "repository":
            from .repo_trial import verify

            module.write_text(src)
            return verify(folder, rows[key], lambda: execute(folder, names), result)
        if file_only:
            return file_trial(src, rows[key], run, result)
        seen = set()
        first = next(line for line in old.splitlines() if line.strip())

        def mutations():
            test = extract(x, ROOT)["test"]
            for candidate in propose(src, start, old, test, base["tail"]):
                yield "static", "mutation", candidate

            for value in variants(dedent(old).strip(), src, start, test, base["tail"]):
                candidate = indent(value, first[: len(first) - len(first.lstrip())])
                if not check(src, start, old, candidate):
                    yield "static", "search", candidate

        for model, field, value in chain(candidates(key, rows), mutations()):
            if not value.strip() or value in seen or suspicious(old, value):
                continue
            seen.add(value)
            edit = indent(
                dedent(value.rstrip("\n")),
                first[: len(first) - len(first.lstrip(" \t"))],
            )
            if edit == old:
                continue
            outcome = run(src[:start] + edit + src[start + len(old) :])
            result["attempts"].append(
                dict(model=model, field=field, prediction=value, **outcome)
            )
            if outcome["status"] == "pass" and outcome["ids"] == base["ids"]:
                return result | dict(status="verified")
        return result | dict(status="unresolved")


def main(which, file_only=False):
    TEST_CACHE.mkdir(exist_ok=True, parents=True)
    Path("reports/archive").mkdir(exist_ok=True)
    manifest = {
        r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())
    }
    rows = (
        {}
        if file_only
        else {
            (r["case"], r["model"]): r
            for f in ("strong", "scale", "comparison")
            for r in json.loads(Path("docs/assets/" + f + ".json").read_text())["rows"]
        }
    )
    for path in sorted(
        Path("bench").glob(
            "repo-round*.jsonl"
            if file_only == "repository"
            else "file-round*.jsonl"
            if file_only
            else "retry-*.jsonl"
        )
    ):
        for line in path.read_text(encoding="utf8").splitlines():
            record = json.loads(line)
            k = record["case"] if file_only else (record["case"], "revisions")
            rows.setdefault(k, []).append(record)
    if file_only and set(rows) != set(manifest):
        raise ValueError("Incomplete model-only inputs")
    counts = Counter()
    with Path("reports/history-" + which + ".jsonl").open("w") as log:
        for x in list(cases(ROOT))[:105]:
            key = x["case"]
            if NATIVE.get(key, group(key.split("/")[0])) != which:
                continue
            try:
                result = trial(x, manifest[key], rows, file_only)
            except Exception as exc:
                result = dict(status="setup_error", error=str(exc)[:350])
            print(json.dumps(dict(case=key, **result)), file=log, flush=True)
            counts[result["status"]] += 1
            print(key, result["status"], flush=True)
    print(counts)


if __name__ == "__main__":
    main(
        sys.argv[1],
        "repository" if "--repository" in sys.argv else "--file-only" in sys.argv,
    )
