import pytest
from bench.history import targets, execute
from types import SimpleNamespace


def test_named_tests():
    assert targets("python -m unittest -q tests.demo.Suite.test_run") == [
        "tests/demo.py::Suite::test_run"
    ]
    assert targets("pytest test.py::test_list[v1-a]") == ["test.py::test_list[v1-a]"]


@pytest.mark.parametrize(
    "case",
    [
        "pytest ../outside.py::test_x",
        "pytest /root/a.py::test_1",
        "pytest -foo.py::test_x",
        "echo x; rm",
        "pytest tests.py",
    ],
)
def test_no_shell_or_unscoped_tests(case):
    with pytest.raises(ValueError):
        targets(case)


@pytest.mark.parametrize(
    "code,state,want",
    [
        (0, "SKIPPED", "blocked"),
        (0, "PASSED", "pass"),
        (1, "FAILED", "fail"),
        (2, "ERROR", "blocked"),
    ],
)
def test_isolation(monkeypatch, tmp_path, code, state, want):
    def run(cmd, **kwargs):
        assert (
            "--network=none" in cmd and "--read-only" in cmd and "--cap-drop=ALL" in cmd
        )
        assert not kwargs.get("shell")
        return SimpleNamespace(
            stdout=f"test_sample.py::test_issue {state} [100%]".encode(),
            returncode=code,
        )

    monkeypatch.setattr("bench.history.subprocess.run", run)
    assert execute(tmp_path, ["test_sample.py::test_issue"])["status"] == want
