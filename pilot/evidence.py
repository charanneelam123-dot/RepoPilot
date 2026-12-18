"""High-precision candidate templates triggered by test evidence, never by project IDs."""

import ast
import re
import string
import tokenize
import io
from textwrap import dedent, indent
from .localized import check


def examples(test):
    """Extract literal evidence without importing a test or evaluating expressions."""
    try:
        root = ast.parse(dedent(test))
    except (ValueError, SyntaxError, RecursionError):
        literals = []
        try:
            for tok in tokenize.generate_tokens(io.StringIO(test).readline):
                if tok.type == tokenize.STRING and tok.string.startswith(
                    ("'", chr(34))
                ):
                    literals.append(ast.literal_eval(tok.string))
        except (SyntaxError, ValueError, tokenize.TokenError, RecursionError):
            pass
        return literals, [], []
    literals = []
    assertions = []
    identities = []
    for node in ast.walk(root):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            literals.append(node.value)
        if isinstance(node, ast.Assert):
            yes = not (
                isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)
            )
            call = node.test if yes else node.test.operand
            if isinstance(call, ast.Call):
                for v in ast.walk(call):
                    if isinstance(v, ast.Constant) and isinstance(v.value, str):
                        assertions.append((v.value, yes))
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "attr", None) == "assertEqual"
            and len(node.args) == 2
        ):
            lhs, rhs = node.args
            if (
                isinstance(lhs, ast.Call)
                and len(lhs.args) == 1
                and isinstance(rhs, ast.Constant)
                and isinstance(lhs.args[0], ast.Constant)
            ):
                value = lhs.args[0].value
                if (
                    type(value) in (int, float, str, bool)
                    and value.__class__ is rhs.value.__class__
                    and value == rhs.value
                ):
                    identities.append(
                        (getattr(lhs.func, "id", ""), type(value).__name__)
                    )
    return literals, assertions, identities


def rules(old, test, scope):
    code = dedent(old)
    padding = old[: len(old) - len(old.lstrip(" \t"))]
    literals, assertions, identities = examples(test)
    # Preserve a known exception policy, extending an existing handler only.
    exc = re.search(r"except\s+(\(?[a-zA-Z, ]+\)?):", code)
    if exc:
        existing = exc[1].strip("()").split(", ")
        for name in (
            "OverflowError",
            "KeyError",
            "IndexError",
            "UnicodeDecodeError",
            "TypeError",
            "ValueError",
        ):
            clue = name.removesuffix("Error").lower()
            if name not in existing and (
                name in test or (clue == "overflow" and "overflow" in test.lower())
            ):
                yield (
                    "exception evidence",
                    old.replace(
                        exc[0], "except (" + ", ".join(existing + [name]) + "):", 1
                    ),
                )
    # The test expects a longer option with the same stem, e.g. --dry vs --dry-run.
    for option in re.findall(r"--[a-zA-Z][\w-]*", code):
        matches = {
            v
            for literal in literals
            for v in re.findall(r"--[a-zA-Z][\w-]*", literal)
            if v.startswith(option + "-")
        }
        if len(matches) == 1:
            yield "option extension", old.replace(option, matches.pop(), 1)
    if "pathsep" in test.lower():
        for quote in ('"', "'"):
            for separator in (":", ";"):
                needle = ".split(" + quote + separator + quote + ")"
                if needle in code:
                    yield (
                        "platform delimiter",
                        old.replace(needle, ".split(os.pathsep)"),
                    )
    # Compare a quoted format string with actual argument tokens from a regression test.
    for match in re.finditer(r"""(['"])(['"])([^'"\n]{1,100})\2\1\.format\(""", code):
        body = match[3]
        if "{" not in body:
            continue
        try:
            pattern = "".join(
                re.escape(lit) + (".+?" if field is not None else "")
                for lit, field, _, _ in string.Formatter().parse(body)
            )
        except ValueError:
            continue
        if len(pattern) > 120 or pattern.count(".+?") != 2:
            continue
        if any(
            re.fullmatch(pattern, x)
            for x in literals
            if len(x) < 150 and x.strip("\"'") == x
        ):
            yield (
                "argument quoting",
                old.replace(match[0], match[1] + body + match[1] + ".format("),
            )
    # A positive and negative command example distinguish a token from a substring.
    cmp = re.search(r"""(['"])(\w+)\1 in ([A-Za-z_]\w*(?:\.\w+)*)""", code)
    if cmp and assertions:
        word = cmp[2]
        expr = cmp[3]
        if any(yes and text == word for text, yes in assertions) and any(
            not yes and word in text and text.split()[:1] != [word]
            for text, yes in assertions
        ):
            yield (
                "token boundary",
                old.replace(cmp[0], f"({expr}.split()[:1] == [{word!r}])", 1),
            )
    # Guard a positional token lookup only if a negative example is too short.
    split = re.search(r"([\w.]+\.split\(\))\[(\d+)\]", code)
    if split and code.startswith("return ") and int(split[2]) < 16:
        strings = [v for v in literals if len(v.split()) <= int(split[2])]
        if strings and "assert not " in test:
            yield (
                "token count",
                padding
                + "return (len("
                + split[1]
                + ") > "
                + split[2]
                + " and ("
                + code[7:]
                + "))",
            )
    # An explicit identity example suggests preserving inputs of that type.
    guard = re.fullmatch(r"if (\w+) is None:\s+return None", code)
    if guard:
        for fn, kind in identities:
            if fn and "def " + fn + "(" in scope and kind in ("int", "float"):
                x = guard[1]
                yield (
                    "identity example",
                    indent(
                        f"if {x} is None or isinstance({x}, {kind}):\n    return {x}",
                        padding,
                    ),
                )


def choose(task, attempts):
    src, pos, old = task["source"], task["start"], task["old"]
    for reason, pred in rules(old, task["test"], src[max(0, pos - 500) : pos]):
        if not check(src, pos, old, pred):
            return pred, reason
    return attempts[-1]["prediction"], "model"
