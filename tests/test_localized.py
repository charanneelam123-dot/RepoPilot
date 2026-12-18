import os
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from pilot import agent, api, evidence, github, localized

URL = "https://github.com/example/sample"
FILES = {
    "src/fees.py": "def fee(price):\n    return price - 4\n",
    "tests/test_fees.py": "from src.fees import fee\ndef test_total():\n    assert fee(9)==13\n",
}
OLD = "    return price - 4"
NEW = "    return price + 4"


@pytest.mark.parametrize(
    "line", ["src/fees.py:2", "src/fees.py:2-2", "/tmp/src/fees.py:2: TypeError"]
)
def test_region(line):
    focus = agent.identify_region(FILES, "", line)
    assert focus == dict(path="src/fees.py", start=16, old=OLD)


@pytest.mark.parametrize(
    "line",
    [
        "tests/test_fees.py:3",
        "src/fees.py:0",
        "src/fees.py:999",
        "src/fees.py:2-1",
        "not.py:42",
        "../src/fees.py:2",
        "src/fees.py:12-99999",
    ],
)
def test_region_rejection(line):
    assert agent.identify_region(FILES, line, "") == {}


def test_explicit_before_trace():
    assert agent.identify_region(FILES, "src/fees.py:2", "src/fees.py:1")["old"] == OLD


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.invalid/a/r/issues/4",
        URL + "/issues/0",
        URL + "/issues/-1",
        URL + "/issues/3?next=evil",
        URL + "/pull/3",
        URL + "/issues/3/extra",
        URL + "/issues/03",
        URL + "/issues/4#discussion",
    ],
)
def test_bad_issue_url(url, monkeypatch):
    monkeypatch.setattr(github.httpx, "get", Mock(side_effect=AssertionError))
    with pytest.raises(ValueError):
        github.intake(url)


def response(data):
    r = Mock()
    r.raise_for_status.return_value.json.return_value = data
    return r


@pytest.mark.parametrize("data", [dict(number=7, pull_request={}), dict(number=3)])
def test_issue_identity(data, monkeypatch):
    monkeypatch.setattr(github.httpx, "get", lambda *a, **k: response(data))
    with pytest.raises(ValueError):
        github.intake(URL + "/issues/7")


def test_issue_with_body(monkeypatch):
    stub = Mock(
        return_value=response(
            dict(
                title="Test",
                body="https://invalid.example",
                number=7,
                updated_at="stamp",
            )
        )
    )
    monkeypatch.setattr(github.httpx, "get", stub)
    out = github.intake(URL + "/issues/7/", "Extra context")
    assert out["issue_updated"] == "stamp"
    assert out["issue"].endswith("Extra context")
    stub.assert_called_once_with(
        "https://api.github.com/repos/example/sample/issues/7",
        timeout=15,
        follow_redirects=False,
    )


def test_missing_issue():
    with pytest.raises(ValueError):
        github.intake(URL)


@pytest.mark.parametrize(
    "raw",
    [
        "return price + 4",
        "    return price + 4\n",
        chr(96) * 3 + "python\nreturn price + 4\n" + chr(96) * 3,
    ],
)
def test_whitespace(raw):
    assert localized.normalize(raw, OLD) == NEW


@pytest.mark.parametrize(
    "wrong", ["", "return price - 4", "    return price - 4 # no change", "    bad("]
)
def test_invalid(wrong):
    assert localized.check(FILES["src/fees.py"], 16, OLD, wrong)


def test_bad_offsets():
    with pytest.raises(ValueError):
        localized.check("a=1", 0, "b=1", "a=2")


def test_repeat_and_improve():
    stub = Mock()
    stub.post.side_effect = [response({"response": OLD}), response({"response": NEW})]
    out = localized.solve(
        stub,
        "tiny",
        "src/fees.py",
        FILES["src/fees.py"],
        16,
        OLD,
        FILES["tests/test_fees.py"],
    )
    assert len(out) == 2
    assert out[-1]["prediction"] == NEW and not out[-1]["error"]
    assert "No change" in stub.post.call_args.kwargs["json"]["prompt"]
    assert "test_total" in stub.post.call_args.kwargs["json"]["prompt"]


@pytest.mark.parametrize(
    "old,test,needle",
    [
        ("return '--dry'", "expected = '--dry-run'", "--dry-run"),
        ("except LookupError:", "def test_overflow():pass", "OverflowError"),
        ("return env.split(';')", "def test_pathsep():pass", "os.pathsep"),
        (
            "return 'run' in cmd",
            "assert check('run')\nassert not check('runner')",
            "split()",
        ),
        ("return cmd.split()[2] == 'x'", "assert not check('short')", "len("),
        (
            "if v is None:\n    return None",
            "self.assertEqual(convert(8),8)",
            "isinstance(v, int)",
        ),
    ],
)
def test_evidence_generalizes_to_other_names(old, test, needle):
    assert needle in next(evidence.rules(old, test, "def convert(v):"))[1]


@pytest.mark.parametrize(
    "old,test",
    [
        ("return '--dry'", "expected = '--dry-run --dry-all'"),
        ("except ValueError:", "def test_ok():pass"),
        ("return 'go' in cmd", "assert check('go')"),
        ("if v is None:\n    return None", "self.assertEqual(other(5),5)"),
        ("return cmd.split()[1]", "assert check('abc')"),
    ],
)
def test_unsupported_rule(old, test):
    assert not list(evidence.rules(old, test, "def convert(v):"))


@pytest.mark.skipif(not os.getenv("PILOT_DOCKER_TEST"), reason="requires Docker")
def test_issue_to_review(monkeypatch):
    monkeypatch.setattr(
        github.httpx,
        "get",
        lambda *a, **kw: response(
            dict(number=9, title="Wrong fee in src/fees.py:2", body="Expected 13")
        ),
    )
    monkeypatch.setattr(
        github,
        "snapshot",
        lambda name: dict(
            repo=name, sha="a" * 40, branch="main", tree="b" * 40, files=FILES
        ),
    )

    def generate(client, model, **data):
        assert "assert fee(9)==13" in data["test"]
        return [dict(prediction=NEW)]

    monkeypatch.setattr(localized, "solve", generate)
    c = TestClient(api.app)
    r = c.post(
        "/runs", headers={"x-pilot": "local"}, json={"url": URL + "/issues/9"}
    ).json()
    assert r["status"] == "review", r
    assert r["sha"] == "a" * 40 and r["issue_url"] == URL + "/issues/9"
    assert NEW in r["diff"] and r["before"]["code"] == 1 and r["after"]["code"] == 0
    assert (
        c.post(
            "/runs/" + r["id"] + "/approve",
            headers={"x-review-key": "no"},
            json={"approve": True, "digest": r["digest"]},
        ).status_code
        == 403
    )
