import pytest

from bench.history import candidates, suspicious, MODEL, LARGE, SMALL
from bench.report_trials import attribution


@pytest.mark.parametrize(
    "before, after",
    [
        ("pattern", "<bug>pattern"),
        ("plot(xs)", "plot(range(0, 11, 2))"),
        ("return data, ids", "return data"),
        ("def f(t=None):", "def f(t=time.time()):"),
        ("run()", "pytest.skip()"),
        ("self.ready = False", "self.ready = True"),
    ],
)
def test_reject_shortcuts(before, after):
    assert suspicious(before, after)


def test_preserve_dynamic_edit():
    assert not suspicious("plot(xs)", "plot(range(0, len(xs), step))")


def test_order_and_credit():
    rows = {("x", m): dict(raw="a", prediction="b") for m in (MODEL, LARGE, SMALL)}
    rows["x", "revisions"] = [dict(model=MODEL, prediction="c")]
    steps = [dict(field=f) for _, f, _ in candidates("x", rows)]
    assert [s["field"] for s in steps] == ["raw"] * 3 + ["revision"] + [
        "prediction"
    ] * 3
    assert attribution(steps[:4]) == "model"
    assert attribution(steps) == "rules"
    with pytest.raises(ValueError):
        attribution(steps[::-1])
