import os
import pytest
from fastapi.testclient import TestClient
from pilot import agent, api, github, runner

FILES = {
    "calc.py": "def add(a,b):\n    return a-b\n",
    "labels.py": "label='minus'\n",
    "test_calc.py": "from calc import add\nfrom labels import label\ndef test_add():\n    assert add(2,3)==5 and label=='plus'\n",
}
URL = "https://github.com/example/demo"
ISSUE = "add(2,3) returns -1 instead of 5. The operation label should be plus."
FIX = agent.Proposal(
    diagnosis="Subtracts instead of adding and uses the wrong label",
    edits=[
        dict(path="calc.py", old="a-b", new="a+b"),
        dict(path="labels.py", old="'minus'", new="'plus'"),
    ],
)
client = TestClient(api.app)


def result(ok):
    return dict(
        code=0 if ok else 1,
        log="test_calc.py::test_add " + ("PASSED" if ok else "FAILED") + " [100%]",
        seconds=1,
    )


@pytest.fixture
def mock(monkeypatch):
    monkeypatch.setattr(
        github,
        "snapshot",
        lambda name: dict(
            repo=name, branch="main", sha="abc", files=FILES, tree="tree"
        ),
    )
    monkeypatch.setattr(agent, "propose", lambda s: FIX)
    monkeypatch.setattr(
        runner,
        "run",
        lambda files: result(
            "a+b" in files["calc.py"] and "plus" in files["labels.py"]
        ),
    )
    monkeypatch.setenv("REPOPILOT_REVIEW_KEY", "review")
    monkeypatch.setenv("REPOPILOT_GITHUB_TOKEN", "fake")
    monkeypatch.setattr(github, "publish", lambda r: "draft")


def test_approval(mock):
    assert client.get("/").status_code == 200
    r = client.post(
        "/runs", headers={"X-Pilot": "local"}, json=dict(url=URL, issue=ISSUE)
    ).json()
    assert r["status"] == "review" and len(r["changes"]) == 2
    path = "/runs/" + r["id"] + "/approve"

    def approve(key="review", digest=r["digest"], approve=True):
        return client.post(
            path,
            headers={"X-Review-Key": key},
            json=dict(digest=digest, approve=approve),
        )

    assert approve("bad").status_code == 403
    assert approve(digest="bad").status_code == 409
    assert approve(approve=False).status_code == 409
    assert approve().json() == {"pr": "draft"}
    assert approve().status_code == 409


@pytest.mark.parametrize(
    "path",
    [
        "test_calc.py",
        "tests/helpers.py",
        "../other.py",
        "conftest.py",
        "setup.py",
        ".github/x.py",
    ],
)
def test_deny(path):
    assert not agent.editable(path)


@pytest.mark.parametrize(
    "url",
    [
        "http://github.com/a/b",
        "https://github.com/a/..",
        "https://localhost/x/y",
        "https://github.com/a/b/issues",
    ],
)
def test_urls(url):
    with pytest.raises(ValueError):
        github.repo_name(url)


def test_green(mock, monkeypatch):
    monkeypatch.setattr(runner, "run", lambda f: result(True))
    assert agent.investigate(URL, ISSUE)["status"] == "not_reproduced"


def test_missing_test(mock, monkeypatch):
    monkeypatch.setattr(
        runner,
        "run",
        lambda f: result(False)
        if f == FILES
        else dict(code=0, log="different.py::test_other PASSED"),
    )
    r = agent.investigate(URL, ISSUE)
    assert r["status"] == "failed" and len(r["attempts"]) == 1


def test_retry(mock, monkeypatch):
    monkeypatch.setattr(
        agent,
        "propose",
        lambda s: FIX
        if s.get("attempts")
        else agent.Proposal(diagnosis="incomplete", edits=FIX.edits[:1]),
    )
    r = agent.investigate(URL, ISSUE)
    assert r["status"] == "review" and len(r["attempts"]) == 2


def test_tools():
    from pilot.tools import server
    import asyncio

    assert {t.name for t in asyncio.run(server.list_tools())} == {
        "map_issue",
        "investigate",
    }


@pytest.mark.skipif(
    not os.getenv("PILOT_DOCKER_TEST"), reason="requires built Docker image"
)
def test_container(mock, monkeypatch):
    monkeypatch.setattr(runner, "run", REAL_RUN)
    report = agent.investigate(URL, ISSUE)
    assert report["status"] == "review", report
    assert report["before"]["code"] == 1 and report["after"]["code"] == 0


REAL_RUN = runner.run


def test_regression_analysis():
    old = dict(log="x.py::a PASSED\nx.py::b FAILED\nx.py::c PASSED")
    new = dict(
        log="x.py::a FAILED\nx.py::b PASSED\nE   assert 3 == 4\n" + "noise" * 500
    )
    analysis = agent.analyze(old, new)
    assert analysis["regressions"] == ["x.py::a", "x.py::c"]
    assert analysis["missing"] == ["x.py::c"]
    assert analysis["fixed"] == ["x.py::b"]
    assert "assert 3" in analysis["evidence"]


def test_duplicate_budget(mock, monkeypatch):
    calls = []

    def fail(files):
        calls.append(files)
        return result(False)

    monkeypatch.setattr(runner, "run", fail)
    report = agent.investigate(URL, ISSUE)
    assert len(report["attempts"]) == 4
    assert len(calls) == 2
    assert report["status"] == "rejected"
    assert "Repeated" in report["attempts"][-1]["error"]


@pytest.mark.parametrize(
    "docker",
    [
        False,
        pytest.param(
            True,
            marks=pytest.mark.skipif(
                not os.getenv("PILOT_DOCKER_TEST"), reason="requires Docker"
            ),
        ),
    ],
)
def test_revision_loop(mock, monkeypatch, docker):
    if docker:
        monkeypatch.setattr(runner, "run", REAL_RUN)
    seen = []

    def revise(url, **kwargs):
        import httpx
        import json

        payload = json.loads(kwargs["json"]["prompt"].split("\n", 1)[1])
        prev = payload["previous"]
        seen.append(prev)
        if len(seen) > 1:
            assert prev["failures"]["remaining"] == ["test_calc.py::test_add"]
            assert "+    return a+b" in prev["failed_patch"]
            if docker:
                assert "minus" in prev["traceback"]
        edits = FIX.edits[:1] if len(seen) <= 2 else FIX.edits
        if len(seen) == 3:
            assert "Repeated" in prev["rejected"][0]
        proposal = agent.Proposal(diagnosis="repair", edits=edits)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"response": proposal.model_dump_json()},
        )

    monkeypatch.setattr(agent, "propose", REAL_PROPOSE)
    monkeypatch.setattr(agent.httpx, "post", revise)
    report = agent.investigate(URL, ISSUE)
    assert report["status"] == "review"
    assert len(seen) == 3
    assert report["after"]["code"] == 0
    assert report["attempts"][-1]["analysis"]["fixed"] == ["test_calc.py::test_add"]


REAL_PROPOSE = agent.propose
