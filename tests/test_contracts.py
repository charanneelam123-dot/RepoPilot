"""Independent safety, repository analysis and verification contracts."""

import pytest
import ast
from pilot import agent, index, probes, memory, runner, github
from bench import score
from unittest.mock import patch


@pytest.mark.parametrize(
    "path",
    [
        "https://github.com/owner/repo.git/extra",
        "https://github.com/owner/a?x=3",
        "https://github.com/owner/a#x",
        "file:///a/b",
        "https://github.com/../repo",
        "https://github.com/owner/.",
        "https://github.com/owner/a b",
        "https://github.com/o/r%2Fextra",
        "https://github.com.evil/o/r",
        "https://user@github.com/o/r",
        "https://github.com:443/a/b",
        "https://github.com/a/r\n",
        "https://github.com/a/b//",
        "https://github.com//a",
        "git@github.com:owner/repo",
        "https://github.com/a/é",
        "https://github.com/owner/a\\b",
        "https://github.com/owner/..",
    ],
)
def test_reject_urls(path):
    with pytest.raises(ValueError):
        github.repo_name(path)


@pytest.mark.parametrize(
    "url",
    [
        "a/b",
        "alice/code-42",
        "Team_4/release_v1",
        "pandas-dev/pandas",
        "owner/repo.py",
        "test-user/RepoPilot",
        "a123/b2",
        "x/.github",
    ],
)
def test_valid_urls(url):
    assert github.repo_name("https://github.com/" + url + "/") == url


@pytest.mark.parametrize(
    "path",
    [
        "a/../b.py",
        "/absolute.py",
        "./x.py",
        "a/./b.py",
        "c:/drive.py",
        "d:\\a.py",
        "a//b.py",
        "a/.",
        "../a.py",
        "data.tar",
        "pkg\\x.py",
        "foo.py/",
        "a.py.txt",
        "",
        "test.js",
        "a/.//evil.py",
    ],
)
def test_tar_boundary(path, monkeypatch):
    monkeypatch.setattr(runner.shutil, "which", lambda _: True)
    with pytest.raises(ValueError):
        runner.run({path: "pass"})


@pytest.mark.parametrize(
    "path",
    [
        "tests/utils.py",
        "pkg/test/data.py",
        "some/testing/helper.py",
        "test_x.py",
        "foo_test.py",
        "pkg/conftest.py",
        "sitecustomize.py",
        "usercustomize.py",
        "setup.py",
        "pytest.py",
        "pkg/.cache/mod.py",
        ".venv/lib/a.py",
        "pkg/Test/f.py",
        "pkg/TESTS/helpers.py",
        ".hidden.py",
        "a/../x.py",
    ],
)
def test_block_test_edits(path):
    s = dict(context=[path], files={path: "x=0"})
    with pytest.raises(ValueError):
        agent.apply_edits(
            s,
            agent.Proposal(diagnosis="bad", edits=[dict(path=path, old="0", new="1")]),
        )


@pytest.mark.parametrize(
    "issue,args,value",
    [
        ("add(1,2) == 3", (1, 2), 3),
        ("inc(-1) -> 0", (-1,), 0),
        ("parse('4') should return 4", ("4",), 4),
        ("is_ok(None) should equal False", (None,), False),
        ("flip(True) -> False", (True,), False),
        ("empty() == []", (), []),
        ("trim(' hi ') == 'hi'", (" hi ",), "hi"),
        ("half(3) == 1.5", (3,), 1.5),
        ("join(['x','y']) -> 'xy'", (["x", "y"],), "xy"),
        ("keys({'a':2}) == ['a']", ({"a": 2},), ["a"]),
        ("case('é') == 'É'", ("é",), "É"),
        ("missing(2) -> None", (2,), None),
    ],
)
def test_test_generation(issue, args, value):
    name = issue.split("(")[0]
    code = probes.from_issue(issue, {"pkg/mod.py": f"def {name}(*args):pass"})
    root = ast.parse(code)
    assert root.body[0].module == "pkg.mod"
    comparison = root.body[1].body[0].test
    assert ast.literal_eval(comparison.left.args[0].value) == list(args)
    assert ast.literal_eval(comparison.comparators[0]) == value


@pytest.mark.parametrize(
    "bad",
    [
        "add(foo) == 3",
        "add(2) == bad",
        'add(1) == os.getenv("X")',
        "add(x=1) -> 3",
        "add(**k) == 3",
        "add(2) == 2+2",
        "add(lambda:2) == 1",
        "add(2) == [x for x in x]",
        "import os",
        "nothing",
        "missing(2) == 4",
        "add(3) = 1",
        "add(f()) == 2",
        "add(1) ==",
        "add(x.y) == 3",
        "add(1) -> 3 or True",
    ],
)
def test_no_dynamic_examples(bad):
    assert probes.from_issue(bad, {"m.py": "def add(x):pass"}) is None


@pytest.mark.parametrize(
    "source,path",
    [
        ("import util", "util.py"),
        ("from pkg import mod", "pkg/mod.py"),
        ("import a.b.c", "a/b/c.py"),
        ("from . import x", "pkg/x.py"),
        ("from .. import foo", "foo.py"),
        ("from pkg.mod import foo", "pkg/mod.py"),
        ("import util as u", "src/util.py"),
        ("from app import a as b", "app/a.py"),
        ("import tools", "tools/__init__.py"),
        ("from .cache import get", "pkg/cache.py"),
        ("from a.b import c", "a/b/c.py"),
        ("import math, other", "other.py"),
    ],
)
def test_import_graph(source, path):
    _, edges = index.symbols({"pkg/main.py": source, path: "pass"})
    assert path in edges["pkg/main.py"]


@pytest.mark.parametrize(
    "before,after,exit_code",
    [
        ("FAILED", "PASSED", 0),
        ("FAILED", "SKIPPED", 0),
        ("FAILED", "XPASS", 0),
        ("FAILED", "FAILED", 1),
        ("FAILED", "PASSED", 1),
        ("FAILED", "XFAIL", 0),
        ("FAILED", "ERROR", 1),
        ("FAILED", "PASSED", 5),
        ("FAILED", "INVALID", 0),
        ("FAILED", "PASSED", 137),
        ("FAILED", "PASSED", 125),
        ("FAILED", "PASSED", 2),
    ],
)
def test_verification(before, after, exit_code):
    s = dict(
        files={},
        changes={},
        diff="patch",
        before={"code": 1, "log": "t.py::test_x " + before},
    )
    with patch.object(
        runner, "run", return_value={"code": exit_code, "log": "t.py::test_x " + after}
    ):
        assert (agent.verify(s)["status"] == "review") == (
            exit_code == 0 and after == "PASSED"
        )


@pytest.mark.parametrize(
    "old,new",
    [
        ("n-1", "n+1"),
        ("True", "False"),
        ("42", "43"),
        ("None", "[]"),
        ("a and b", "a or b"),
        ("min(a,b)", "max(a,b)"),
        ("a/b", "a//b"),
        ("a[0]", "a[-1]"),
        ("1.5", "2.5"),
        ("x==y", "x!=y"),
        ("sorted(a)", "list(a)"),
        ("sum(a)", "len(a)"),
    ],
)
def test_reference_replay(old, new):
    item = dict(old=old, new=new, file="core.py", pre="", post="")
    assert score.attempt(item, "value=" + old, "value=" + new, new) == "reference AST"
    assert score.attempt(item, "value=" + old, "value=" + new, old) == "unchanged"
    assert score.attempt(item, "value=" + old, "value=" + new, "(") == "rejected"


def test_rank_with_semantics():
    r = index.search(
        {"a.py": "pass", "b.py": "pass"}, "q", embed=lambda _: [[1, 0], [0, 1], [1, 0]]
    )
    assert r["context"][0] == "b.py"


def test_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOPILOT_DB", str(tmp_path / "m.db"))
    for i in range(103):
        memory.save(dict(id=str(i), repo="a/b", status="review", changes={"m.py": "x"}))
    assert len(memory.history()) == 100
    assert not memory.read("1")
    assert memory.prior("a/b") == ["m.py"] and not memory.prior("a/c")


def test_truncation_blocks():
    with patch.object(
        runner, "run", return_value=dict(code=1, log="t::t FAILED", truncated=True)
    ):
        assert agent.baseline({"files": {}})["status"] == "blocked"


def test_test_generation_ambiguous():
    assert (
        probes.from_issue("f(1) == 2", {"x.py": "def f():pass", "y.py": "def f():pass"})
        is None
    )
