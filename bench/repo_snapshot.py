"""Prepare public buggy snapshots. Never send labels or reference code to generation."""

import json
import io
import tarfile
import time
import zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import httpx
from .run import cases


ROOT = Path("reports/repositories")


def snapshot(x):
    key = x["case"]
    path = ROOT / (key.replace("/", "-") + ".zip")
    if path.exists():
        return
    repo = x["repo"].removeprefix("https://github.com/").rstrip("/")
    source = Path("reports/archive/" + key.replace("/", "-") + "-base.txt").read_text(
        encoding="utf8"
    )
    x = dict(
        x,
        base=json.loads(Path("bench/expanded.json").read_text()).get(
            x["base"], x["base"]
        ),
    )
    for i in range(4):
        try:
            response = httpx.get(
                f"https://codeload.github.com/{repo}/tar.gz/{x['base']}",
                timeout=100,
                follow_redirects=True,
            )
            response.raise_for_status()
            with tarfile.open(fileobj=io.BytesIO(response.content), mode="r:gz") as tar:
                files = {}
                for m in tar:
                    if m.isfile() and m.name.endswith(".py") and "/" in m.name:
                        files[m.name.split("/", 1)[1]] = (
                            tar.extractfile(m)
                            .read()
                            .decode("utf8", errors="replace")
                            .replace("\r\n", "\n")
                        )
            if x["file"] not in files:
                raise ValueError("missing module")
            restored = files[x["file"]] != source
            files[x["file"]] = source
            temp = path.with_suffix(".tmp")
            with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
                for name in sorted(files):
                    z.writestr(name, files[name])
            temp.replace(path)
            print(key, len(files), "restored" if restored else "original", flush=True)
            return
        except Exception as e:
            if i == 3:
                print(key, str(e)[:145], flush=True)
            time.sleep(1 + i)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    inputs = list(islice(cases(Path("reports/data")), 105))
    labels = {x["case"]: x["file"] for x in inputs}
    Path("reports/labels.json").write_text(json.dumps(labels))
    logs = {
        r["case"]: r["base"]["tail"]
        for f in Path("reports").glob("history-*-50489489508.jsonl")
        for r in map(json.loads, f.read_text(encoding="utf8").splitlines())
    }
    assert set(logs) == set(labels)
    context = json.loads(Path("reports/context.json").read_text())
    Path("reports/problems.json").write_text(
        json.dumps({k: dict(test=context[k]["test"], failure=logs[k]) for k in labels})
    )
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(snapshot, inputs))
