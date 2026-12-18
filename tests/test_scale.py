import json
from copy import deepcopy
import pytest
from pydantic import ValidationError
from bench.scale import read_log, verify_pair, cascade, LARGE
from pilot.api import Request


def trace():
    return {
        "a": dict(
            test_hash="test",
            seconds=1,
            attempts=[dict(prompt_hash="abc", seconds=1, error="")],
        )
    }


@pytest.mark.parametrize(
    "field", ["test_hash", "prompt_hash", "seconds", "error", "case"]
)
def test_pair(field):
    old = trace()
    new = deepcopy(old)
    verify_pair(old, new)
    if field == "case":
        new.clear()
    elif field == "test_hash":
        new["a"][field] = "different"
    else:
        new["a"]["attempts"][0][field] = 2
    with pytest.raises(ValueError):
        verify_pair(old, new)


def test_trace(tmp_path):
    path = tmp_path / "trace"
    rows = [dict(case=i, model=LARGE, model_digest="fixed") for i in range(105)]

    def read():
        path.write_text("\n".join(map(json.dumps, rows)))
        return read_log(path, LARGE)

    assert len(read()) == 105
    rows[0]["model_digest"] = "changed"
    with pytest.raises(ValueError, match="Model"):
        read()
    rows[0] = rows[1]
    with pytest.raises(ValueError, match="105"):
        read()


@pytest.mark.parametrize(
    "primary,backup,pick",
    [("", "", "big"), ("bad", "", "small"), ("bad", "bad", "big")],
)
def test_fallback(primary, backup, pick):
    big, small = trace(), trace()
    big["a"]["attempts"][0]["error"] = primary
    small["a"]["attempts"][0]["error"] = backup
    row = dict(case="a", calls=2, seconds=4, raw="big")
    result = cascade([row], [row | dict(raw="small")], big, small)[0]
    assert result["raw"] == pick
    assert result["seconds"] == (8 if primary else 4)
    assert result["calls"] == (4 if primary else 2)


def test_request_model():
    assert Request(url="repo", model=LARGE).model == LARGE
    assert Request(url="repo").model == ""
    with pytest.raises(ValidationError):
        Request(url="repo", model="unknown-cloud-model")
