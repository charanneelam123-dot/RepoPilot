"""Positive controls for the scorer only. Every input is a known maintainer patch."""

import json
import os
from pathlib import Path
import pytest
from .run import cases
from .score import attempt, get_pair

root = Path(os.environ.get("BUGSINPY_ROOT", "reports/data"))
items = list(cases(root))[:105]
manifest = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
if len(items) != 105 or {x["case"] for x in items} != manifest.keys():
    raise ValueError("Expected the 105 pinned cases")


@pytest.mark.parametrize("item", items, ids=lambda x: x["case"])
def test_scorer_accepts_maintainer_patch(item):
    source, target = get_pair(item, manifest[item["case"]])
    assert attempt(item, source, target, item["new"]) == "reference AST"
    assert attempt(item, source, target, item["old"]) == "unchanged"
