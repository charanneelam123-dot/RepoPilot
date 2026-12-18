"""Download only pinned source text, never import historical modules."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import time
from pathlib import Path
import httpx
from .run import cases

CACHE = Path("reports/archive")


def fetch(x):
    repo = x["repo"].removeprefix("https://github.com/").rstrip("/")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise ValueError(repo)
    result = dict(case=x["case"])
    for side in ["fix", "base"]:
        dest = CACHE / (x["case"].replace("/", "-") + "-" + side + ".txt")
        revision = x[side]
        if len(revision) < 40 and x["case"] in {
            "pandas/151",
            "pandas/126",
            "pandas/56",
            "pandas/96",
            "pandas/150",
            "pandas/135",
            "pandas/140",
            "pandas/82",
        }:
            assert side == "base"
            other = CACHE / (x["case"].replace("/", "-") + "-fix.txt")
            rows = other.read_bytes().decode().splitlines(keepends=True)
            start = x["line"] - 1
            end = start + len(x["new"].split("\n"))
            assert "".join(rows[start:end]).rstrip("\n") == x["new"], x["case"]
            rows[start:end] = [x["old"] + "\n"]
            data = "".join(rows).encode()
            blob = hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest()
            assert blob.startswith(x["blob"]), x["case"]
            dest.write_bytes(data)
            result["method"] = "reverse patch + Git blob prefix"
        if not dest.exists():
            url = f"https://raw.githubusercontent.com/{repo}/{revision}/{x['file']}"
            for attempt in range(3):
                try:
                    res = httpx.get(url, timeout=20, follow_redirects=False)
                    res.raise_for_status()
                    dest.write_bytes(res.content)
                    break
                except httpx.HTTPError:
                    time.sleep(1 + attempt)
        if dest.exists():
            result[side] = hashlib.sha256(dest.read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    import sys

    CACHE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(fetch, list(cases(Path(sys.argv[1])))[:105]))
    print(len(rows), sum("base" in r and "fix" in r for r in rows))
    Path("bench/manifest.json").write_text(json.dumps(rows, indent=2))
