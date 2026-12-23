import pytest
from fastapi.testclient import TestClient
from pilot import agent, api, github, runner, index, memory


@pytest.mark.parametrize(
    "before,after",
    [
        (dict(code=0, log="a::t PASSED"), dict(code=0, log="a::t PASSED")),
        (dict(code=1, log="a::t ERROR"), dict(code=0, log="a::t PASSED")),
        (
            dict(code=1, log="a::t FAILED", truncated=True),
            dict(code=0, log="a::t PASSED"),
        ),
        (
            dict(code=1, log="a::t FAILED"),
            dict(code=0, log="a::t PASSED", truncated=True),
        ),
        (dict(code=1, log="a::t FAILED\nb::k PASSED"), dict(code=0, log="a::t PASSED")),
        (dict(code=1, log="a::t FAILED"), dict(code=0, log="a::t PASSED\nb::k PASSED")),
        (dict(code=1, log="a::t FAILED"), dict(code=0, log="")),
        (dict(code=137, log="a::t FAILED"), dict(code=0, log="a::t PASSED")),
    ],
)
def test_evidence_gates(monkeypatch, before, after):
    monkeypatch.setattr(runner, "run", lambda files: after)
    assert (
        agent.verify(dict(before=before, files={}, changes={}, diff=""))["status"]
        == "failed"
    )


def test_green_suite_generated_example(monkeypatch):
    monkeypatch.setattr(
        github,
        "snapshot",
        lambda name: dict(
            files={"calc.py": "def add(a,b):return a-b"}, sha="a", repo=name
        ),
    )

    def execute(files):
        bad = "test_repopilot_issue.py" in files and "a-b" in files["calc.py"]
        return dict(
            code=int(bad),
            log="test_other.py::test_ok PASSED\ntest_repopilot_issue.py::test_issue_example "
            + ("FAILED" if bad else "PASSED")
            if len(files) > 1
            else "test_other.py::test_ok PASSED",
        )

    monkeypatch.setattr(runner, "run", execute)
    monkeypatch.setattr(
        agent,
        "propose",
        lambda s: agent.Proposal(
            diagnosis="operator", edits=[dict(path="calc.py", old="a-b", new="a+b")]
        ),
    )
    events = []
    r = agent.investigate(
        "https://github.com/test/demo", "add(2,3) == 5", events.append
    )
    assert r["status"] == "review" and "assert add" in r["generated_test"]
    assert memory.read(r["id"])["digest"] == r["digest"]
    assert [e["node"] for e in events[-1]] == [
        "load",
        "baseline",
        "generate",
        "plan",
        "repair",
        "verify",
    ]


def test_history_and_job_local_headers():
    c = TestClient(api.app)
    assert "trialPanel" in c.get("/").text
    for path in ["/jobs/random", "/history", "/history/random"]:
        assert c.get(path).status_code == 422
    assert c.get("/history", headers={"x-pilot": "local"}).json() == []
    assert c.get("/history", headers={"x-pilot": "other"}).status_code == 403


def test_no_model_credentials(monkeypatch):
    with pytest.raises(ValueError):
        github.publish({})


def test_no_network_when_docker_absent(monkeypatch):
    monkeypatch.setattr(runner.shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="Docker unavailable"):
        runner.run({})


def test_bad_embedding_fallback():
    assert (
        "unavailable"
        in index.search({"a.py": "pass"}, "q", embed=lambda _: [])["retrieval"]
    )


def test_symbol_focus():
    src = "def irrelevant():\n    pass\n" + "# x\n" * 1500 + "def divide():return 1/0\n"
    assert "def divide" in index.search({"a.py": src}, "divide")["snippets"]["a.py"]


def test_network_boundary(monkeypatch):
    args = []
    monkeypatch.setattr(runner.shutil, "which", lambda _: "docker")

    def intercept(cmd, **kwargs):
        args.extend(cmd)
        raise RuntimeError("captured")

    monkeypatch.setattr(runner.subprocess, "Popen", intercept)
    with pytest.raises(RuntimeError):
        runner.run({"m.py": "pass"})
    assert {
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--user=65534:65534",
        "--security-opt=no-new-privileges",
    } <= set(args)
    assert "-v" not in args and "--privileged" not in args
