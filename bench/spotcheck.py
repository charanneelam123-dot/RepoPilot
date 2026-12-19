"""Post-hoc Docker checks on additional AST matches. Not an unbiased test set."""

import ast
import json
import sys
from pathlib import Path
from textwrap import indent, dedent
from .run import cases
from .strong import MODEL
from .score import get_pair
from pilot.runner import run


def function(module, name):
    node = next(
        n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == name
    )
    node.decorator_list = []
    return ast.unparse(node)


def script(key, source):
    tree = ast.parse(source)
    if key == "thefuck/19":
        return (
            """from types import SimpleNamespace as Cmd
def replace_argument(script, old, new):return script.replace(old,new,1)
"""
            + function(tree, "get_new_command")
            + """
def test_issue():
    assert get_new_command(Cmd(script='git push upstream'))=='git push --force-with-lease upstream'
"""
        )
    if key == "thefuck/2":
        expr = next(
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and n.lineno == 121
            and getattr(n.func, "attr", "") == "split"
        )
        return (
            """from types import SimpleNamespace
def test_issue():
    for delimiter in (':',';'):
        os=SimpleNamespace(pathsep=delimiter,environ={'PATH':delimiter.join(['one','two'])})
        paths="""
            + ast.unparse(expr)
            + """
        assert paths==['one','two']
"""
        )
    if key == "tornado/11":
        return (
            """from types import SimpleNamespace
"""
            + function(tree, "_read_body")
            + """
def test_issue():
    client=SimpleNamespace(is_client=False,_read_chunked_body=lambda x:x)
    for header in ('Chunked','chunked','CHUNKED'):
        assert _read_body(client,200,{'Transfer-Encoding':header},17)==17
"""
        )
    if key == "PySnooper/3":
        return (
            """from types import SimpleNamespace
from pathlib import Path
pycompat=SimpleNamespace(PathLike=Path)
"""
            + function(tree, "get_write_function")
            + """
def test_issue(tmp_path):
    target=tmp_path/'events.log'
    write=get_write_function(str(target))
    write('first')
    write('second')
    assert target.read_text()=='firstsecond'
"""
        )
    if key == "cookiecutter/1":
        return (
            """import os,logging,json,io
from collections import OrderedDict
logger=logging.getLogger()
def open(file,mode='r',encoding=None):
    return io.open(file,mode,encoding=encoding or 'ascii')
"""
            + function(tree, "generate_context")
            + """
def test_issue(tmp_path):
    path=tmp_path/'config.json'
    path.write_bytes(json.dumps({'title':'caf\\u00e9'},ensure_ascii=False).encode('utf8'))
    assert generate_context(str(path))['config']['title']=='caf\\u00e9'
"""
        )
    if key == "pandas/48":
        node = next(
            n for n in ast.walk(tree) if isinstance(n, ast.Try) and n.lineno == 1081
        )
        return (
            """from types import SimpleNamespace
class Data:
    dtype='int'
    def ravel(self):return self
    def reshape(self,*shape):return shape
    @classmethod
    def _from_sequence(cls,values,dtype):raise TypeError()
def test_issue():
    block=SimpleNamespace(values=Data())
    result=Data()
"""
            + indent(ast.unparse(node), "    ")
            + """
    assert result==(1,-1)
"""
        )
    if key == "black/3":
        node = next(
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and n.lineno == 396
            and getattr(n.func, "attr", "") == "Path"
        )
        return (
            """from types import SimpleNamespace
click=SimpleNamespace(Path=lambda **kw:kw)
def test_issue():
    config="""
            + ast.unparse(node)
            + """
    assert config['exists'] and config['file_okay'] and not config['dir_okay']
"""
        )
    raise ValueError(key)


KEYS = (
    "thefuck/19",
    "thefuck/2",
    "tornado/11",
    "PySnooper/3",
    "cookiecutter/1",
    "pandas/48",
    "black/3",
)


def execute(key, src):
    r = run({"test_issue.py": script(key, src)})
    if r["code"] == 0 and "test_issue.py::test_issue PASSED" in r["log"]:
        return "passed"
    if r["code"] == 1 and "test_issue.py::test_issue FAILED" in r["log"]:
        return "failed"
    raise ValueError(r["log"][-500:])


def main(root):
    items = {x["case"]: x for x in list(cases(root))[:105]}
    hashes = {r["case"]: r for r in json.loads(Path("bench/manifest.json").read_text())}
    rows = json.loads(Path("docs/assets/comparison.json").read_text())["rows"]
    rows += json.loads(Path("docs/assets/scale.json").read_text())["rows"]
    rows += json.loads(Path("docs/assets/scale.json").read_text())["fallback"]["rows"]
    rows += json.loads(Path("docs/assets/interactive.json").read_text())
    strong = json.loads(Path("docs/assets/strong.json").read_text())["rows"]
    primary = {r["case"]: r for r in strong if r["model"] == MODEL}
    results = {}
    for key in KEYS:
        item = items[key]
        src, ref = get_pair(item, hashes[key])
        entry = {"before": execute(key, src), "control": execute(key, ref)}
        print(key, entry, flush=True)
        assert entry == {"before": "failed", "control": "passed"}
        start = sum(map(len, src.splitlines(keepends=True)[: item["line"] - 1]))
        old = item["old"]
        assert src[start : start + len(old)] == old
        for row in rows:
            if row["case"] != key or (
                row["outcome"] != "reference AST"
                and row["model"] != "Codex interactive review"
            ):
                continue
            edit = indent(
                dedent(row["prediction"].rstrip("\n")),
                old[: len(old) - len(old.lstrip(" \t"))],
            )
            entry[row["model"]] = execute(
                key, src[:start] + edit + src[start + len(old) :]
            )
        for field in ("raw", "prediction"):
            text = primary[key][field]
            label = MODEL + " " + field
            if not text.strip():
                entry[label] = "empty"
                continue
            edit = indent(
                dedent(text.rstrip("\n")), old[: len(old) - len(old.lstrip(" \t"))]
            )
            try:
                entry[label] = execute(
                    key, src[:start] + edit + src[start + len(old) :]
                )
            except (SyntaxError, StopIteration, ValueError):
                entry[label] = "unverified"
        results[key] = entry
        print(key, entry, flush=True)
    Path("spotcheck.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
