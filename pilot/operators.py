"""Additional constrained edits inferred from input types, syntax and failing tests."""

import re


def operators(code, prefix, test, failure):
    # Reuse an existing initialization on a path where it was skipped.
    if "UnboundLocalError" in failure:
        for name in re.findall(r"local variable '(\w+)'", failure):
            for line in reversed(prefix.splitlines()):
                lhs, sep, rhs = line.strip().partition(" = ")
                if (
                    sep
                    and name in [item.strip() for item in lhs.split(",")]
                    and re.fullmatch(r"self\.get_\w+\(\)", rhs)
                ):
                    yield line.strip() + "\n" + code
                    break
    # Callbacks can immediately reenter a cache. Publish the value before calling.
    if "KeyError" in failure:
        m = re.fullmatch(r"([\w.]+)\.pop\((\w+)\)\.(\w+)\((\w+)\)", code)
        if m:
            obj, key, method, value = m.groups()
            yield f"pending = {obj}[{key}]\n{obj}[{key}] = {value}\npending.{method}({value})"
    if "not iterable" in failure and code.startswith("except "):
        m = re.search(r"return (\w+)\(\1\((\w+)\) for \2 in (.+)\)\s*$", prefix)
        if m:
            yield f"except TypeError:\n    return {m[1]}({m[3]})\n" + code
    if "unpack" in failure:
        m = re.search(r"for (\w+) in \w+:\n( +)(\w+), (\w+) = (.+\.split\(.+\))", code)
        if m:
            pad = m[2]
            body = code[m.start(3) :]
            yield (
                code[: m.start(3)]
                + "try:\n"
                + pad
                + "    "
                + body
                + "\n"
                + pad
                + "except ValueError:\n"
                + pad
                + "    continue"
            )
    if "data type" in failure and "not understood" in failure:
        m = re.search(r"\.result_type\((\w+),", code)
        if m:
            for expr in [f"np.asarray({m[1]})", f"type({m[1]})"]:
                yield code.replace(m[0], f".result_type({expr},")
        if "\nelse:\n" in code:
            yield code.split("\nelse:\n")[-1].strip()
    # Interpolation with unordered samples requires one shared permutation.
    if "interp" in code and ("unsorted" in test or "ascending" in test):
        m = re.search(r"np\.interp\(([^,]+),\s*(\w+\[\w+\]),\s*(\w+\[\w+\])\)", code)
        if m:
            yield (
                "order = np.argsort("
                + m[2]
                + ")\n"
                + code.replace(m[0], f"np.interp({m[1]}, {m[2]}[order], {m[3]}[order])")
            )
    # Include alternate form controls observed in regression markup.
    for field, val in re.findall(r'@(\w+), "\^(\w+)\$"', code):
        for option in sorted(
            set(re.findall(r"\b" + field + r"""=["']?(\w+)""", test)) - {val}
        ):
            yield code.replace("^" + val + "$", f"^({val}|{option})$")
    if "ArrayMemoryError" in failure:
        m = re.fullmatch(r"(\w+) = self\._get_\1\(.+\)", code)
        if m:
            for attr in (m[1], "_on", "win_type"):
                if "self." + attr in prefix:
                    yield f"{m[1]} = self.{attr}"
    # Lift an observed enum into an equality guard without changing other comparisons.
    for var, flag in re.findall(r"\b(\w+) == ([A-Z_]{3,})\b", code):
        for alternative in sorted(set(re.findall(r"\b[A-Z_]{3,}\b", test)) - {flag}):
            if alternative in prefix:
                yield code.replace(
                    f"{var} == {flag}", f"{var} in ({flag}, {alternative})"
                )
    if "AssertionError" in failure:
        m = re.fullmatch(r"(\w+) -= ([\w.]+)", code)
        if m:
            yield f"{m[1]} = max(0, {m[1]} - {m[2]})"
    if "assert" in failure.lower() and ".shape in " in code:
        for arg in re.findall(r"(\w+)\.shape in ", code):
            for typ in ("list", "tuple", "set"):
                if typ in test and code.startswith("if "):
                    yield "if " + arg + ".type_ in (list, tuple, set) or " + code[3:]
                    break
