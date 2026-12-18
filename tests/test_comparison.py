import json
import pytest
from bench import comparison, context
from pilot import agent, runner
from pilot.localized import fingerprint, prompt_for


def test_collect_only_matching_regression(tmp_path, monkeypatch):
    folder = tmp_path / "projects/lib/bugs/3"
    folder.mkdir(parents=True)
    (folder / "run_test.sh").write_text("pytest tests/case.py::TestApp::test_change")
    (tmp_path / "lib-3.txt").write_text(
        "class TestApp:\n    def test_change(self):\n        assert True\nclass Different:\n    def test_change(self):\n        assert False\n"
    )
    monkeypatch.setattr(context, "ROOT", tmp_path)
    case = dict(
        case="lib/3",
        test="tests/case.py",
        repo="https://github.com/sample/repo",
        file="src/app.py",
    )
    assert "assert True" in context.extract(case, tmp_path)["test"]
    assert "False" not in context.extract(case, tmp_path)["test"]
    assert not context.extract(case | {"file": "tests/case.py"}, tmp_path)["test"]


def test_replay_rejects_wrong_test(tmp_path, monkeypatch):
    task = dict(path="module.py", start=0, old="a=1", source="a=1", test="assert a==2")
    monkeypatch.setattr(
        comparison, "prepare", lambda _: [(str(i), task) for i in range(105)]
    )
    log = tmp_path / "log"
    rec = dict(model=comparison.MODELS[0], test_hash="unknown", attempts=[])
    log.write_text("\n".join(json.dumps(rec | dict(case=str(i))) for i in range(105)))
    with pytest.raises(ValueError, match="evidence changed"):
        comparison.predictions(tmp_path, [log, log])


@pytest.mark.parametrize("count", [0, 1, 104, 106])
def test_partial_cannot_publish(tmp_path, monkeypatch, count):
    monkeypatch.setattr(
        comparison, "prepare", lambda _: [(str(i), {}) for i in range(105)]
    )
    log = tmp_path / "log"
    log.write_text("\n".join(json.dumps(dict(case=str(i))) for i in range(count)))
    with pytest.raises(ValueError, match="Incomplete"):
        comparison.predictions(tmp_path, [log, log])


def test_prompt_inputs_exclude_reference():
    task = dict(path="module.py", start=0, old="a=1", source="a=1", test="assert a==2")
    assert fingerprint(prompt_for(**task)) != fingerprint(
        prompt_for(**(task | {"test": "assert a==4"}))
    )
    with pytest.raises(TypeError):
        prompt_for(**task, reference="a=2")


def test_empty_suite_can_gain_a_failure(monkeypatch):
    def fake(files):
        assert "test_repopilot_issue.py" in files
        return {"code": 1, "log": "test_repopilot_issue.py::test_issue_example FAILED"}

    monkeypatch.setattr(runner, "run", fake)
    result = agent.generate(
        dict(
            files={"maths.py": "def add(a,b):return a-b"},
            before={"code": 5, "log": ""},
            issue="add(1,2) == 3",
        )
    )
    assert result["status"] == "repair"
    assert result["original"]["code"] == 5 and result["before"]["code"] == 1
