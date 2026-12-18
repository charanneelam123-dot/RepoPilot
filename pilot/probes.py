"""Generate only literal, standalone regression examples described by the issue."""

import ast
import keyword
import re


def from_issue(issue, files):
    m = re.search(
        r"(\b[a-zA-Z]\w*\([^\n()]*\))\s*(?:==|should return|should equal|->)\s*([^\n;]+)",
        issue,
    )
    if not m:
        return None
    try:
        call = ast.parse(m[1], mode="eval").body
        if (
            not isinstance(call, ast.Call)
            or not isinstance(call.func, ast.Name)
            or call.keywords
        ):
            return None
        args = [ast.literal_eval(a) for a in call.args]
        target = ast.literal_eval(m[2])
        paths = []
        for path, text in files.items():
            if not path.endswith(".py") or not all(
                n.isidentifier() and not keyword.iskeyword(n) and not n.startswith("_")
                for n in path[:-3].split("/")
            ):
                continue
            if any(
                isinstance(n, ast.FunctionDef) and n.name == call.func.id
                for n in ast.parse(text).body
            ):
                paths.append(path)
        if len(paths) != 1:
            return None
        module = paths[0][:-3].replace("/", ".")
        return f"from {module} import {call.func.id}\n\ndef test_issue_example():\n    assert {call.func.id}(*{args!r}) == {target!r}\n"
    except (SyntaxError, ValueError, RecursionError):
        return None
