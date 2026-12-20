import json
import pytest
from bench import repo_model
from bench.repo_trial import verify
from bench.file_model import MODEL, digest


def test_search_then_select(monkeypatch):
    files = {"first.py": "def here(): return 1", "second.py": "def there(): return 0"}
    replies = iter(
        [
            dict(search="there"),
            dict(read="second.py"),
            dict(edits=[dict(before="0", after="1")]),
        ]
    )

    def infer(prompt):
        assert "gold_target" not in prompt
        return json.dumps(next(replies))

    monkeypatch.setattr(repo_model, "infer", infer)
    r = repo_model.agent(files, "there should return one")
    assert r["path"] == "second.py"
    assert len(r["trace"]) == 3


def test_isolation(tmp_path):
    file = tmp_path / "module.py"
    file.write_text("x=0")
    data = dict(base=dict(ids=["case"]), attempts=[])
    row = dict(
        path=file.name,
        model=MODEL,
        edits=[dict(before="0", after="1")],
        source_hash=digest("x=0"),
    )

    def run():
        assert file.read_text() == "x=1"
        return dict(status="pass", ids=["case"])

    assert verify(tmp_path, [row], run, data)["status"] == "verified"
    assert file.read_text() == "x=0"
    for name in ["../module.py", "tests/module.py", "test_case.py", "/module.py"]:
        with pytest.raises(ValueError):
            verify(tmp_path, [dict(row, path=name)], run, data)
    assert (
        verify(tmp_path, [dict(row, path="missing.py")], run, data)["status"]
        == "unresolved"
    )
    assert (
        verify(tmp_path, [row], lambda: dict(status="pass", ids=["other"]), data)[
            "status"
        ]
        == "unresolved"
    )


def test_automatic_feedback(tmp_path, monkeypatch):
    from bench import autopilot

    src = tmp_path / "choice.py"
    src.write_text("x=0")

    def execute(folder, tests):
        return dict(
            status="pass" if src.read_text() == "x=2" else "fail",
            ids=["test"],
            tail="wrong value",
        )

    def agent(files, task):
        assert files == {"choice.py": "x=0"}
        n = len(json.loads(task)["failed"]) + 1
        return dict(
            path="choice.py",
            edits=[dict(before="0", after=str(n))],
            trace=[],
            source_hash=digest("x=0"),
        )

    monkeypatch.setattr(autopilot, "execute", execute)
    monkeypatch.setattr(autopilot, "agent", agent)
    result = autopilot.repair(tmp_path, ["test"], "wrong value")
    assert result["status"] == "verified"
    assert len(result["attempts"]) == 2
    assert src.read_text() == "x=0"


def test_missing_import_is_separate(tmp_path):
    src = tmp_path / "module.py"
    src.write_text("x=0")
    row = dict(
        path=src.name,
        model=MODEL,
        edits=[dict(before="0", after="1")],
        source_hash=digest("x=0"),
    )
    result = dict(base=dict(ids=[]), control=dict(ids=["test"]), attempts=[])

    def run():
        return dict(status="pass", ids=["test"])

    assert (
        verify(tmp_path, [row], run, result, collection=True)["status"]
        == "collection_repaired"
    )
    assert verify(tmp_path, [row], run, result)["status"] == "unresolved"


def test_joint_edits_restore(tmp_path):
    files = [tmp_path / name for name in ("a.py", "b.py")]
    for path in files:
        path.write_text("x=0")
    a, b = [
        dict(
            path=f.name, source_hash=digest("x=0"), edits=[dict(before="0", after="1")]
        )
        for f in files
    ]

    def run():
        assert all(p.read_text() == "x=1" for p in files)
        return dict(status="pass", ids=["test"])

    result = verify(
        tmp_path,
        [dict(a, model=MODEL, additional=[b])],
        run,
        dict(base=dict(ids=["test"]), attempts=[]),
    )
    assert result["status"] == "verified"
    assert all(p.read_text() == "x=0" for p in files)
