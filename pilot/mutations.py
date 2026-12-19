"""Small failure-conditioned transformations. No dataset identifiers or reference edits."""

import re
from textwrap import dedent, indent
from .localized import check
from .operators import operators


def alternatives(code, prefix, test, failure):
    yield from operators(code,prefix,test,failure)
    if "TypeError" in failure and "not iterable" in failure:
        for m in re.finditer(r"except (\w+Error):", code):
            if m[1] != "TypeError":
                yield code.replace(m[0], f"except ({m[1]}, TypeError):")
    if "NoneType" in failure:
        for left, right in re.findall(r"([\w.]+)\s*[<>]=?\s*([\w.]+)", code):
            for side in (right, left):
                for flag in ("is None or", "is not None and"):
                    yield code.replace(left + " ", f"{side} {flag} {left} ", 1)
    if "IndexError" in failure:
        for name in re.findall(r"([\w.]+)\[0\]", code):
            yield f"if {name}:\n" + indent(code, "    ")
        for name, arg in re.findall(r"([\w.]+)\.pop\((\w+)\)", code):
            yield f"if {arg} < len({name}):\n" + indent(code, "    ")
    if "read-only" in failure:
        for name in re.findall(r"^\s*(\w+)\[.*\]\s*=", code, re.M):
            yield f"{name} = {name}.copy()\n" + code
    if "UnicodeDecodeError" in failure:
        for m in re.finditer(r"(\w+)\((\w+)\)", code):
            for mode in ("replace", "ignore"):
                yield code.replace(m[0], f"{m[1]}({m[2]}, errors='{mode}')")
            yield code.replace(m[0], f"{m[1]}({m[2]}, encoding='latin-1')")
    if "ValueError" in failure and "unpack" in failure:
        for m in re.finditer(r"\.split\((['\"])(\\n)\1\)", code):
            yield code.replace(m[0], ".splitlines()")
    if "ValueError" in failure and code.startswith("return "):
        for word in ("None", "pass"):
            yield (
                "try:\n"
                + indent(code, "    ")
                + "\nexcept ValueError:\n    "
                + ("return None" if word == "None" else word)
            )
    if "ValueError" in failure and "rank" in failure:
        for m in re.finditer(r"(\w+)\.\w+\((\w+),\s*axis=-1\)", code):
            yield code.replace(m[0], f"{m[1]}.flatten({m[2]})")
    if "not raised" in failure and "not in" in code:
        for m in re.finditer(r"(['\"])(:)\1 not in ([\w.]+)", code):
            yield code.replace(m[0], f"'://' not in {m[3]}")
    if "assert" in failure.lower():
        for m in re.finditer(r"(\w+) = dict\((\w+)\)\s*\n\s*\1.update\((\w+)\)", code):
            yield code.replace(m[0], f"{m[1]} = dict({m[3]})\n{m[1]}.update({m[2]})")
        for m in re.finditer(
            r"(\w+(?:\.\w+)*\.get)\((['\"][^'\"]+['\"]),\s*\1\((['\"][^'\"]+['\"])\)\)",
            code,
        ):
            yield code.replace(m[0], f"{m[1]}({m[3]}, {m[1]}({m[2]}))")
        for k, v in re.findall(r"(\w+)=(True|False)\b", test):
            if code.startswith(("if ", "def ", "class ")) or k + "=" in code:
                continue
            if code.endswith(")") and "(" in code:
                yield code[:-1] + f", {k}={v})"
            yield code.rstrip(",") + f", {k}={v}"
    for m in re.finditer(r"lambda ([\w, ]+):\s*not (\w+)$", code):
        yield code + f"({m[1]})"
    if code.startswith("raise ") and "assert" in failure:
        for cond in reversed(re.findall(r"^\s*if ([\w.]+):", prefix, re.M)):
            if "error" in cond:
                yield (
                    f"if {cond}:\n" + indent(code, "    ") + "\nelse:\n    return None"
                )
                break
    if "AttributeError" in failure and code.startswith("if ") and code.endswith(":"):
        for arg in re.findall(r"(\w+)=", test):
            if re.search(r"\b" + arg + r"\b", prefix):
                yield code[:-1] + f" and {arg}:"
    for m in re.finditer(r"(\w+) /= (.+)$", code):
        backend = re.match(r"(\w+)\.", m[2])
        if backend and "zero" in test.lower():
            yield code + f" + {backend[1]}.epsilon()"
    if "UnboundLocalError" in failure:
        for name in re.findall(r"local variable '(\w+)'", failure):
            for line in reversed(prefix.splitlines()):
                if line.strip().startswith(name + " = "):
                    yield line.strip() + "\n" + code
                    break


def propose(source, start, old, test, failure, limit=4):
    code = dedent(old).strip("\n")
    padding = next(line for line in old.splitlines() if line.strip())
    padding = padding[: len(padding) - len(padding.lstrip())]
    seen = set()
    for value in alternatives(
        code, source[max(0, start - 1800) : start], test, failure
    ):
        pred = indent(value, padding)
        if pred in seen or check(source, start, old, pred):
            continue
        seen.add(pred)
        yield pred
        if len(seen) >= limit:
            return
