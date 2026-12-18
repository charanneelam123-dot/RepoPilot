"""Score external, interactive proposals separately from autonomous model runs."""

from pathlib import Path
import sys
import json
import hashlib
from collections import Counter
from .run import cases
from .score import replay

LABEL = "Codex interactive review"
DIGEST = "ab6728df111d4b81a2a9824568781d811d9c1f8a9421ba2172832c5c37b5c486"


def score(root, source):
    proposals = json.loads(source)
    refs = {x["case"]: x["new"].strip() for x in list(cases(root))[:105]}
    if len(proposals) != 105 or {r["case"] for r in proposals} != refs.keys():
        raise ValueError("Require one prediction for every case")
    rows = replay(
        root,
        [
            dict(
                case=r["case"],
                prediction=r["prediction"],
                model=LABEL,
                seconds=None,
                exact=r["prediction"].strip() == refs[r["case"]],
            )
            for r in proposals
        ],
    )
    counts = Counter(r["outcome"] for r in rows)
    if counts["unscored"]:
        raise ValueError("Incomplete replay")
    print(counts)
    return rows


if __name__ == "__main__":
    source = Path("bench/interactive.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(source).hexdigest() != DIGEST:
        raise ValueError("Frozen proposals changed")
    rows = score(Path(sys.argv[1]), source)
    Path("docs/assets/interactive.json").write_text(json.dumps(rows, indent=2))
