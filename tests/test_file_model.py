import pytest
from bench.file_model import apply, digest
from bench.history import file_trial


def proposal(before="1", after="2"):
    return dict(
        model="fixture",
        source_hash=digest("x=1"),
        edits=[dict(before=before, after=after)],
    )


def test_anchor_and_syntax():
    assert apply("x=1", proposal()["edits"]) == "x=2"
    for src in ["x=11", "x=0"]:
        with pytest.raises(ValueError):
            apply(src, proposal()["edits"])
    with pytest.raises(ValueError):
        apply("x=1", proposal()["edits"] * 2)
    with pytest.raises(SyntaxError):
        apply("x=1", proposal(after="(")["edits"])


def test_file_mode_never_falls_back():
    data = dict(base=dict(ids=["a"]), attempts=[])
    assert file_trial("x=1", [], None, data)["status"] == "unresolved"
    with pytest.raises(ValueError):
        file_trial("x=0", [proposal()], None, data)

    def run(src):
        return dict(status="pass", ids=["a" if src == "x=3" else "other"])

    assert file_trial("x=1", [proposal()], run, data)["status"] == "unresolved"
    assert file_trial("x=1", [proposal(after="3")], run, data)["status"] == "verified"
    assert [x["field"] for x in data["attempts"]] == ["file_model"] * 2
