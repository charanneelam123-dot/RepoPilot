"""Pass only pre-fix modules and regression examples to inference. Score separately."""

from pathlib import Path
import sys
import json
import hashlib
from .run import cases
from .archive import CACHE


def prepare(root):
    contexts = json.loads(Path("reports/context.json").read_text())
    hashes = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
    tasks = []
    for x in list(cases(root))[:105]:
        key = x["case"]
        raw = (CACHE / (key.replace("/", "-") + "-base.txt")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == hashes[key]["base"]
        source = raw.decode().replace("\r\n", "\n")
        start = sum(map(len, source.splitlines(keepends=True)[: x["line"] - 1]))
        old = x["old"]
        assert source[start : start + len(old)] == old, key
        test = contexts[key]["test"]
        assert test.strip(), key
        tasks.append(
            (key, dict(source=source, path=x["file"], start=start, old=old, test=test))
        )
    return tasks


def run(root, out, model):
    tasks = prepare(root)
    from .blind import generate

    generate(tasks, out, model)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
