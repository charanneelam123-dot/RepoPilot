"""Small isolated behavioral controls. Run ONLY in Docker, never import snapshots."""

import ast
import json
import sys
import textwrap
from pathlib import Path
from pilot.runner import run
from .run import cases, MODELS
from .score import get_pair, anchored, indent, dedent

CASES = {
    "luigi/24": (
        "_dict_arg",
        "",
        """assert _dict_arg(None,'--conf',{'a':'b'}) == ['--conf','a=b']
assert _dict_arg(None,'--conf',{}) == []
assert _dict_arg(None,'--conf',{'a':'b c'}) == ['--conf','a=b c']""",
    ),
    "thefuck/21": (
        "match",
        "from types import SimpleNamespace as Cmd",
        """assert not match(Cmd(script='git',stderr=''))
assert match(Cmd(script='git stash',stderr='usage:'))
assert not match(Cmd(script='git push',stderr='usage:'))""",
    ),
    "thefuck/32": (
        "match",
        "from types import SimpleNamespace as Cmd",
        """assert not match(Cmd(script='false'),None)
assert match(Cmd(script='ls src'),None)
assert not match(Cmd(script='ls -a'),None)""",
    ),
    "youtube-dl/11": (
        "str_to_int",
        "import re\ncompat_str=str",
        """assert str_to_int(123) == 123
assert str_to_int('1,234') == 1234
assert str_to_int(None) is None""",
    ),
    "youtube-dl/28": (
        "_htmlentity_transform",
        "import re,html.entities as compat_html_entities\ncompat_chr=chr",
        """assert _htmlentity_transform('#1114112') == '&#1114112;'
assert _htmlentity_transform('amp') == '&'
assert _htmlentity_transform('#65') == 'A'""",
    ),
    "tqdm/7": (
        "RE_SHLEX",
        "import re",
        """assert not RE_SHLEX.findall('word-word')
assert RE_SHLEX.findall('--total 12') == ['total']
assert RE_SHLEX.findall('-v') == ['v']""",
    ),
    "pandas/76": (
        "astype",
        """class Values:
    def astype(self,kind): raise OverflowError()
""",
        "assert probe(Values()) is False",
    ),
}


def fixture(key, source):
    name, setup, checks = CASES[key]
    tree = ast.parse(source)
    if name == "astype":
        node = next(
            n for n in ast.walk(tree) if isinstance(n, ast.Try) and n.lineno == 940
        )
        code = (
            "def probe(data):\n    result=False\n"
            + textwrap.indent(ast.unparse(node), "    ")
            + "\n    return result"
        )
    elif name == "RE_SHLEX":
        node = next(
            n
            for n in tree.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name
        )
        code = ast.unparse(node)
    else:
        node = next(
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef) and n.name == name
        )
        node.decorator_list = []
        code = ast.unparse(node)
    return {
        "test_issue.py": setup
        + "\n"
        + code
        + "\n\ndef test_issue():\n"
        + textwrap.indent(checks, "    ")
        + "\n"
    }


def evaluate(key, source):
    try:
        inputs = fixture(key, source)
    except (SyntaxError, StopIteration, ValueError):
        return "invalid"
    out = run(inputs)
    if out["code"] == 0 and "test_issue.py::test_issue PASSED" in out["log"]:
        return "passed"
    if out["code"] == 1 and "test_issue.py::test_issue FAILED" in out["log"]:
        return "failed"
    return "blocked"


def main(root):
    items = {x["case"]: x for x in list(cases(root))[:105]}
    hashes = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
    rows = {
        (r["case"], r["model"]): r
        for r in map(json.loads, Path("bench/results.jsonl").read_text().splitlines())
    }
    report = {}
    for key in CASES:
        x = items[key]
        src, ref = get_pair(x, hashes[key])
        entry = {"base": evaluate(key, src), "fix": evaluate(key, ref)}
        print(key, entry, flush=True)
        assert entry == {"base": "failed", "fix": "passed"}, key
        for model in MODELS:
            pred = rows[key, model]["prediction"]
            old = x["old"]
            candidate = indent(
                dedent(pred.rstrip("\n")), old[: len(old) - len(old.lstrip(" \t"))]
            )
            chunk = anchored(x, src)
            pos = len(x["pre"]) + 1 if chunk != old else 0
            patched = src.replace(
                chunk, chunk[:pos] + candidate + chunk[pos + len(old) :], 1
            )
            entry[model] = evaluate(key, patched) if pred.strip() else "empty"
        report[key] = entry
        print(key, entry, flush=True)
    Path("behavior.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
