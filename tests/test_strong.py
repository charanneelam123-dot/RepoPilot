import pytest
from bench.blind import generate
from bench.strong import fallback, MODEL, LARGE, SMALL
from pilot.api import Request


def test_disallow_reference_in_generation(tmp_path):
    tasks = [
        (str(i), dict(source="", path="", start=0, old="", test="")) for i in range(105)
    ]
    tasks[-1][1]["new"] = "answer"
    with pytest.raises(ValueError, match="Unexpected input"):
        generate(tasks, tmp_path / "out", MODEL)


@pytest.mark.parametrize(
    "errors,pick,calls",
    [
        ((False, False, False), MODEL, 1),
        ((True, False, False), LARGE, 3),
        ((True, True, False), SMALL, 5),
        ((True, True, True), MODEL, 6),
    ],
)
def test_size_order(errors, pick, calls):
    pool = {}
    traces = {}
    for model, error in zip((MODEL, LARGE, SMALL), errors, strict=True):
        pool[model, "case"] = dict(method="model", prediction=model)
        traces[model] = {
            "case": dict(seconds=1 + error, attempts=[dict(error=error)] * (1 + error))
        }
    (row,) = fallback(pool, traces)
    assert row["prediction"] == pick
    assert row["seconds"] == row["calls"] == calls
    assert Request(url="repo", model=MODEL).model == MODEL
